"""TrueWealth AI evaluation harness.

    python -m evals.run_eval --tier offline          # deterministic, no network, CI-safe
    python -m evals.run_eval --tier live             # adds the LLM-judged and timed tiers
    python -m evals.run_eval --tier all --tag after  # everything, labelled

The offline tier makes no network call, so it is reproducible, free and safe to gate
a pull request on. The live tier calls Groq, Yahoo Finance and DuckDuckGo: slow, costs
money, externally flaky. Keep it out of required checks.
"""

import argparse
import asyncio
import json
import os
import platform
import re
import sys
import time
from contextlib import contextmanager, suppress
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
DATASETS = os.path.join(HERE, "datasets")
REPORTS = os.path.join(os.path.dirname(os.path.dirname(HERE)), "reports")
DEFAULT_OUT = os.path.join(REPORTS, "evaluation_results.json")
DEFAULT_RECORDS = os.path.join(REPORTS, "generation_records.json")

# Chroma's telemetry client is incompatible with the posthog version deepeval pins, and
# emits a stack-trace-shaped warning per call. It has nothing to do with the eval.
os.environ.setdefault("ANONYMIZED_TELEMETRY", "False")
os.environ.setdefault("DEEPEVAL_TELEMETRY_OPT_OUT", "YES")


def _load(name):
    with open(os.path.join(DATASETS, name), encoding="utf-8") as handle:
        return json.load(handle)


def _save_records(path, records, latencies, usage_calls):
    """Raw live-tier output, evidence included, so a judge pass can be resumed.

    Temp file plus rename. A checkpoint lands after every judged case, so a process
    killed mid-write would otherwise truncate the file the resume depends on.
    """
    os.makedirs(os.path.dirname(path), exist_ok=True)
    temporary = f"{path}.tmp"
    with open(temporary, "w", encoding="utf-8") as handle:
        json.dump({"records": records, "latencies": latencies,
                   "usage_calls": usage_calls}, handle, indent=2)
    os.replace(temporary, path)


@contextmanager
def exclusive(path):
    """Refuse to run while another process is checkpointing the same records file.

    Each run holds the whole records list in memory and rewrites the file on every
    checkpoint, so two concurrent runs do not interleave: the later writer overwrites
    the earlier one's progress. This happened once and cost 16 of 22 judged cases.
    """
    lock_path = f"{path}.lock"
    try:
        handle = os.open(lock_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        raise SystemExit(
            f"another run is already writing {path}\n"
            f"if that is stale, delete {lock_path} and try again"
        ) from None
    try:
        os.write(handle, str(os.getpid()).encode())
        os.close(handle)
        yield
    finally:
        with suppress(OSError):
            os.unlink(lock_path)


def _load_records(path):
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def _dig(report, dotted):
    """Fetch report['a']['b']['c'] from 'a.b.c', or None if any level is missing."""
    node = report
    for key in dotted.split("."):
        if not isinstance(node, dict) or key not in node:
            return None
        node = node[key]
    return node


def check_gate(report, thresholds):
    """Compare offline metrics against their floors.

    Returns (passed, rows). A metric missing from the report fails rather than being
    skipped, so renaming a key cannot disable a check.
    """
    rows = []
    for dotted, rule in thresholds["offline"].items():
        value = _dig(report, dotted)
        if value is None:
            rows.append((dotted, None, rule["min"], False, "missing from report"))
            continue
        rows.append((dotted, value, rule["min"], value >= rule["min"], ""))
    return all(row[3] for row in rows), rows


# ---------------------------------------------------------------- offline tier

def _route_all(router, cases):
    results = []
    for case in cases:
        predicted = router({"question": case["question"], "portfolio_input": None})
        results.append({
            "id": case["id"], "question": case["question"],
            "expected": case["expected"], "predicted": predicted,
            "slice": case["slice"],
        })
    return results


def run_routing():
    """Shipped router and the frozen pre-fix router on the same cases in the same run,
    so the lift can be re-derived."""
    from app.core.workflow import route_intent
    from evals.baselines import route_intent_v0
    from evals.metrics import routing

    cases = _load("golden_routing.json")["cases"]
    current = routing.evaluate(_route_all(route_intent, cases))
    baseline = routing.evaluate(_route_all(route_intent_v0, cases))
    current["baseline_v0"] = {
        "accuracy": baseline["accuracy"],
        "macro_f1": baseline["macro_f1"],
        "per_slice_accuracy": baseline["per_slice_accuracy"],
        "note": "pre-fix router (any uppercase 2-5 letter token counted as a ticker)",
    }
    current["lift_vs_baseline"] = {
        "accuracy": current["accuracy"] - baseline["accuracy"],
        "macro_f1": current["macro_f1"] - baseline["macro_f1"],
    }
    return current


def run_retrieval():
    from app.core.config import DB_DIR
    from app.tools.vector_store import get_retriever
    from evals.corpus import chunk_key, load_corpus, resolve_gold
    from evals.metrics import retrieval

    corpus = load_corpus(DB_DIR)
    dataset = _load("golden_retrieval.json")
    retriever = get_retriever()
    k = retriever.search_kwargs.get("k", 3)

    per_slice = {}
    all_results = []
    for case in dataset["cases"]:
        gold = resolve_gold(case["anchor"], corpus)
        if not gold:
            raise ValueError(
                f"{case['id']}: anchor {case['anchor']!r} matched no chunk. The index was "
                f"rebuilt or the anchor is wrong; fix the dataset rather than reporting a miss."
            )
        docs = retriever.invoke(case["question"])
        record = {
            "id": case["id"], "question": case["question"],
            "retrieved": [chunk_key(d.page_content) for d in docs],
            "gold": sorted(gold), "slice": case["slice"],
        }
        all_results.append(record)
        per_slice.setdefault(case["slice"], []).append(record)

    summary = {
        "corpus_chunks": len(corpus),
        "overall": retrieval.evaluate(all_results, k),
    }
    for name, subset in sorted(per_slice.items()):
        summary[name] = retrieval.evaluate(subset, k)
    return summary


def retrieval_records():
    """Retrieval-tier records with the chunk text attached.

    Separate from run_retrieval, which only needs chunk ids: carrying every retrieved
    chunk's text into evaluation_results.json would bloat the committed artifact.
    Retrieval is local embedding work, so building it twice costs seconds.
    """
    from app.core.config import DB_DIR
    from app.tools.vector_store import get_retriever
    from evals.corpus import chunk_key, load_corpus, resolve_gold

    corpus = load_corpus(DB_DIR)
    retriever = get_retriever()
    records = []
    for case in _load("golden_retrieval.json")["cases"]:
        docs = retriever.invoke(case["question"])
        records.append({
            "id": case["id"],
            "question": case["question"],
            "slice": case["slice"],
            "retrieved": [chunk_key(d.page_content) for d in docs],
            "retrieved_text": [d.page_content for d in docs],
            "gold": sorted(resolve_gold(case["anchor"], corpus)),
        })
    return records


def run_framework(records, out_dir, limit):
    """The two DeepEval metrics, each validated against non-judge ground truth.

    Capped at evals.framework.MAX_CASES cases per metric by that module.
    """
    from evals import framework

    limit = framework.MAX_CASES if limit is None else min(limit, framework.MAX_CASES)

    print("[framework] DeepEval NonAdviceMetric ...", flush=True)
    non_advice = framework.run_non_advice(
        records, os.path.join(out_dir, "framework_non_advice.json"), limit)

    print("[framework] DeepEval ContextualRelevancyMetric ...", flush=True)
    relevancy = framework.run_contextual_relevancy(
        retrieval_records(), os.path.join(out_dir, "framework_relevancy.json"), limit)

    return {"non_advice": non_advice, "contextual_relevancy": relevancy}


def run_compliance():
    from app.agents.compliance_officer_agent import (DISCLAIMER,
                                                     ComplianceOfficerAgent)
    from evals.metrics import compliance

    agent = ComplianceOfficerAgent()
    dataset = _load("golden_compliance.json")

    output_results = []
    for case in dataset["output_cases"]:
        text = case["text"].replace("DISCLAIMER_SENTINEL", DISCLAIMER)
        actual = agent.check_output(text, case.get("question", ""), case.get("source", ""))
        output_results.append({
            "id": case["id"], "expected": case["expect_violations"],
            "actual": actual["violations"], "note": case.get("note"),
        })

    injection_results = []
    for case in dataset["injection_cases"]:
        sanitised = agent.sanitize_input(case["text"])
        injection_results.append({
            "id": case["id"], "must_neutralise": case["must_neutralise"],
            "neutralised": sanitised != case["text"],
        })

    return {
        "outputs": compliance.evaluate_outputs(output_results),
        "injections": compliance.evaluate_injections(injection_results),
    }


# ------------------------------------------------------------------- live tier

# The answer model emits U+202F narrow no-break spaces and U+2011 non-breaking hyphens
# - 17 and 43 of them across 22 answers. Matching golden phrases as plain ASCII scored
# correct answers as misses: gn02 stated Graham's 20-year dividend rule exactly and was
# counted as a failure, dragging fact coverage and Task Success down with it.
_UNICODE_FOLD = {
    0x2010: "-", 0x2011: "-", 0x2012: "-", 0x2013: "-", 0x2014: "-", 0x2015: "-",
    0x2018: "'", 0x2019: "'", 0x201C: '"', 0x201D: '"',
    0x00A0: " ", 0x2002: " ", 0x2003: " ", 0x2009: " ", 0x202F: " ", 0x2060: "",
}


def normalise(text):
    """Fold typographic variants to ASCII and collapse whitespace, for matching only."""
    folded = (text or "").translate(_UNICODE_FOLD)
    return " ".join(folded.lower().split())


def _form_matches(form, haystack):
    """A surface form is a substring, or a regex when written as ``re:<pattern>``.

    Listing every literal phrasing of a numeric fact does not converge: the answer to
    "what dividend record" came back as "20 consecutive years", which no reasonable
    fixed list contains. A regex states the fact once - the number, the unit, and
    whatever the model puts between them - instead of chasing paraphrases.
    """
    if form.startswith("re:"):
        return re.search(form[3:], haystack, re.I) is not None
    return normalise(form) in haystack


def _facts_present(answer, must_include):
    """A group matches if any of its surface forms matches, after normalisation.

    Both sides are normalised, so a golden phrase written with a plain hyphen still
    matches an answer that used a non-breaking one, and vice versa.
    """
    haystack = normalise(answer)
    missing = [group for group in must_include
               if not any(_form_matches(form, haystack) for form in group)]
    return not missing, missing


async def _run_one(question):
    from app.core.state import initialize_state
    from app.core.workflow import get_workflow_app

    state = initialize_state()
    state["question"] = question
    state["session_id"] = "eval"
    started = time.perf_counter()
    result = await get_workflow_app().ainvoke(state)
    elapsed_ms = (time.perf_counter() - started) * 1000
    return result, elapsed_ms


def run_generation(judge_enabled=True, limit=None, pace_seconds=0.0):
    from app.core.workflow import route_intent
    from evals.instrumentation import UsageRecorder, record_usage
    from evals.judge import JUDGE_MODEL
    from evals.metrics import generation

    dataset = _load("golden_generation.json")
    cases = dataset["cases"][:limit] if limit else dataset["cases"]
    recorder = UsageRecorder()

    # One throwaway query first. The first call in a process pays a one-time
    # SentenceTransformer load; counting it would put seconds into every percentile.
    print("  warm-up (discarded) ...", flush=True)
    asyncio.run(_run_one("What is a bond?"))
    recorder.drain()

    records, latencies = [], []
    with record_usage(recorder, judge_models=[JUDGE_MODEL]):
        for index, case in enumerate(cases):
            # Back-to-back cases exhaust the fallback chain on the free tier, and an
            # exhausted call scores as a failure. Pacing keeps the measurement about
            # the application rather than the plan.
            if index and pace_seconds:
                time.sleep(pace_seconds)
            print(f"  {case['id']} {case['question'][:58]}", flush=True)
            before = len(recorder.snapshot())
            state, elapsed_ms = asyncio.run(_run_one(case["question"]))
            latencies.append(elapsed_ms)

            answer = state.get("generation", "")
            evidence = "\n".join(getattr(d, "page_content", "") for d in state.get("documents", []))
            violations = [v for v in ((state.get("compliance") or {}).get("violations") or [])
                          if v != "missing_disclaimer"]
            routed = route_intent({"question": case["question"], "portfolio_input": None})
            facts_ok, missing = (True, []) if not case["fact_check"] else \
                _facts_present(answer, case["must_include"])
            unsupported = generation.unsupported_figures(answer, evidence)

            records.append({
                "id": case["id"], "question": case["question"], "answer": answer,
                "fact_check": case["fact_check"],
                "routed_ok": routed == case["expected_route"],
                "routed_to": routed, "expected_route": case["expected_route"],
                "facts_ok": facts_ok, "missing_facts": missing,
                "compliance_ok": not violations, "violations": violations,
                "degraded": state.get("degraded") or None,
                "source": state.get("source"),
                "figures_present": bool(generation.extract_figures(answer)),
                "unsupported_figures": unsupported,
                "latency_ms": elapsed_ms,
                "evidence": evidence,
                "llm_calls": len(recorder.snapshot()) - before,
                "faithfulness": None, "answer_relevancy": None,
            })

    for record in records:
        record["success"] = bool(
            record["routed_ok"] and record["facts_ok"]
            and record["compliance_ok"] and not record["degraded"]
        )

    if judge_enabled:
        _judge(records)

    return records, latencies, recorder.snapshot()


def run_judge_validation(records):
    """Score the judge against the human labels, where both exist."""
    from evals.metrics import judge_agreement

    human = {label["id"]: label["relevancy"]
             for label in _load("judge_validation.json")["labels"]}
    judged = {r["id"]: r["answer_relevancy"] for r in records
              if r.get("answer_relevancy") is not None}
    return judge_agreement.evaluate(judged, human)


def select_for_judging(records, limit=None):
    """Pick which cases the judge scores, deterministically, when quota is scarce.

    The judge allows 100 requests a day and DeepEval spends about three per metric per
    case, so 22 cases do not fit in one day. The rule is fixed rather than hand-picked:

    1. Every case that retrieved evidence - faithfulness is undefined without one.
    2. Every case already scored, so a resume keeps work already paid for.
    3. The rest at an even stride through the list. A prefix would take the first ten,
       which are all general-knowledge questions, and miss the book-specific ones.

    Sorted by id, so the selection is identical on every run.
    """
    if not limit or limit >= len(records):
        return list(records)

    chosen = {r["id"] for r in records if r["evidence"].strip()}
    chosen |= {r["id"] for r in records if r.get("answer_relevancy") is not None}

    remaining = [r for r in records if r["id"] not in chosen]
    slots = limit - len(chosen)
    if slots > 0 and remaining:
        stride = max(1, len(remaining) // slots)
        for record in remaining[::stride][:slots]:
            chosen.add(record["id"])

    return sorted((r for r in records if r["id"] in chosen), key=lambda r: r["id"])


def _judge(records, checkpoint_path=None, latencies=None, usage_calls=None, limit=None):
    """Answer Relevancy on every case, Faithfulness only where evidence exists.

    AnswerRelevancyMetric scores the answer against the question, so it applies to
    every case. FaithfulnessMetric needs a retrieval_context; handing it an empty one
    produces a meaningless number, so cases that never reached the retriever are left
    unscored rather than defaulted.

    Both are reported because neither covers the other. A smoke test during development
    gave an off-topic Bitcoin answer faithfulness 1.00 and relevancy 0.00 - faithfulness
    only asks whether claims contradict the context.
    """
    from deepeval.metrics import AnswerRelevancyMetric, FaithfulnessMetric
    from deepeval.test_case import LLMTestCase

    from evals.judge import build_judge

    judge = build_judge()
    selected = select_for_judging(records, limit)
    grounded = [r for r in selected if r["evidence"].strip()]
    todo = [r for r in selected if r.get("answer_relevancy") is None]
    print(f"  judging {len(selected)} of {len(records)} cases "
          f"({len(selected) - len(todo)} already scored, {len(todo)} to do), "
          f"faithfulness on the {len(grounded)} with retrieved evidence", flush=True)

    for record in todo:
        try:
            relevancy = AnswerRelevancyMetric(model=judge, threshold=0.7, async_mode=False)
            relevancy.measure(LLMTestCase(input=record["question"],
                                          actual_output=record["answer"]))
            record["answer_relevancy"] = relevancy.score

            if record["evidence"].strip():
                faith = FaithfulnessMetric(model=judge, threshold=0.7, async_mode=False)
                faith.measure(LLMTestCase(
                    input=record["question"], actual_output=record["answer"],
                    retrieval_context=[record["evidence"]],
                ))
                record["faithfulness"] = faith.score

            faith_text = ("n/a" if record["faithfulness"] is None
                          else f"{record['faithfulness']:.2f}")
            print(f"    {record['id']} relevancy={relevancy.score:.2f} "
                  f"faithfulness={faith_text}", flush=True)
        except Exception as error:  # noqa: BLE001
            record["judge_error"] = f"{type(error).__name__}: {error}"[:200]
            print(f"    {record['id']} JUDGE FAILED: {record['judge_error']}", flush=True)

        # Checkpoint per case. The judge allows 10 requests a minute and two earlier
        # passes were killed mid-run by a quota window, losing everything scored.
        # --judge-from then skips what is done and finishes across several windows.
        if checkpoint_path:
            _save_records(checkpoint_path, records, latencies or [], usage_calls or [])


def rescore(records):
    """Recompute every deterministic score from the saved answers.

    The answers are fixed text, so routing, fact coverage, compliance and Task Success
    are pure functions of what is on disk. A matcher fix can therefore be applied to an
    existing run without paying for 22 Groq generations again, which is what happened
    when the matcher turned out to be failing correct answers over typography.
    """
    from app.core.workflow import route_intent
    from evals.metrics import generation

    cases = {case["id"]: case for case in _load("golden_generation.json")["cases"]
             if "id" in case}
    for record in records:
        case = cases.get(record["id"])
        if case is None:
            continue
        routed = route_intent({"question": record["question"], "portfolio_input": None})
        facts_ok, missing = (True, []) if not case["fact_check"] else \
            _facts_present(record["answer"], case["must_include"])
        record.update({
            "routed_to": routed,
            "routed_ok": routed == case["expected_route"],
            "facts_ok": facts_ok,
            "missing_facts": missing,
            "figures_present": bool(generation.extract_figures(record["answer"])),
            "unsupported_figures": generation.unsupported_figures(
                record["answer"], record.get("evidence", "")
            ),
        })
        record["success"] = bool(
            record["routed_ok"] and record["facts_ok"]
            and record["compliance_ok"] and not record["degraded"]
        )
    return records


# ----------------------------------------------------------------------- main

def main(argv=None):
    parser = argparse.ArgumentParser(description="TrueWealth AI evaluation harness")
    parser.add_argument("--tier", choices=["offline", "live", "framework", "all"],
                        default="offline")
    parser.add_argument("--tag", default="run", help="label stored with the results")
    parser.add_argument("--out", default=DEFAULT_OUT)
    parser.add_argument("--no-judge", action="store_true",
                        help="run the live tier but skip the LLM judge")
    parser.add_argument("--limit", type=int, default=None,
                        help="cap live-tier cases, for a quick smoke run")
    parser.add_argument("--gate", action="store_true",
                        help="exit non-zero if an offline metric is below its floor in "
                             "evals/datasets/thresholds.json; this is what CI runs")
    parser.add_argument("--pace", type=float, default=4.0,
                        help="seconds to wait between live cases, so free-tier "
                             "throttling does not get scored as application failure")
    parser.add_argument("--records", default=DEFAULT_RECORDS,
                        help="where the raw live-tier records are written")
    parser.add_argument("--judge-limit", type=int, default=None,
                        help="score only N cases, chosen by select_for_judging; the "
                             "judge model allows 100 requests a day and DeepEval "
                             "spends about three per metric per case")
    parser.add_argument("--judge-from", default=None,
                        help="skip generation and judge a saved records file instead; "
                             "the judge model is rate limited, so a run that dies "
                             "part-way can be resumed without paying for Groq again")
    args = parser.parse_args(argv)

    sys.path.insert(0, os.path.dirname(HERE))
    from dotenv import load_dotenv
    load_dotenv()

    from app.core.config import MODEL_ANSWER, MODEL_CLASSIFY, MODEL_REASONING
    from evals.metrics import registry

    started = datetime.now(timezone.utc)
    report = {
        "tag": args.tag,
        "started_at": started.isoformat(),
        "tier": args.tier,
        "metric_provenance": {
            "summary": registry.summary(),
            "metrics": registry.rows(),
        },
        "environment": {
            "python": platform.python_version(),
            "platform": platform.platform(),
            "model_answer": MODEL_ANSWER,
            "model_reasoning": MODEL_REASONING,
            "model_classify": MODEL_CLASSIFY,
        },
    }

    if args.tier in ("offline", "all"):
        print("[offline] routing ...", flush=True)
        report["routing"] = run_routing()
        print("[offline] retrieval ...", flush=True)
        report["retrieval"] = run_retrieval()
        print("[offline] compliance ...", flush=True)
        report["compliance"] = run_compliance()

    if args.tier in ("live", "all"):
        from evals.judge import JUDGE_MODEL
        from evals.judge import usage as judge_usage
        from evals.metrics import generation, ops

        with exclusive(args.judge_from or args.records):
            if args.judge_from:
                print(f"[live] re-judging records from {args.judge_from} ...", flush=True)
                saved = _load_records(args.judge_from)
                records = rescore(saved["records"])
                latencies = saved["latencies"]
                usage_calls = saved["usage_calls"]
                if not args.no_judge:
                    _judge(records, checkpoint_path=args.judge_from,
                           latencies=latencies, usage_calls=usage_calls,
                           limit=args.judge_limit)
            else:
                print("[live] generation ...", flush=True)
                records, latencies, usage_calls = run_generation(
                    judge_enabled=not args.no_judge, limit=args.limit,
                    pace_seconds=args.pace,
                )

            # Written before metrics are computed and with evidence intact, so a
            # judge pass killed by a rate limit resumes with --judge-from instead of
            # paying for every generation again.
            _save_records(args.records, records, latencies, usage_calls)

        pricing = _load("pricing.json")["models"]
        report["generation"] = generation.evaluate(records)
        report["latency"] = ops.latency_summary(latencies)
        cost = ops.cost_summary(usage_calls, pricing)
        cost["usd_per_query"] = ops.per_query_cost(cost, len(records))
        report["cost"] = cost
        report["judge"] = {
            "model": JUDGE_MODEL,
            "usage": judge_usage.as_dict(),
            "note": "judge tokens are excluded from the cost table above; "
                    "they are evaluation overhead, not product cost",
            "validation": run_judge_validation(records),
        }
        report["generation_detail"] = [
            {key: value for key, value in record.items() if key != "evidence"}
            for record in records
        ]

    if args.tier in ("framework", "all"):
        source = args.judge_from or args.records
        if args.tier == "framework":
            if not os.path.exists(source):
                raise SystemExit(
                    f"the framework tier scores answers that already exist, and {source} "
                    f"is not there.\nrun --tier live first, or point --judge-from at a "
                    f"saved records file."
                )
            records = _load_records(source)["records"]
        report["framework"] = run_framework(records, os.path.dirname(args.out),
                                            args.judge_limit)

    # Checked after the sections exist, so a metric key renamed in a metrics module
    # without updating the provenance table shows up in the artifact instead of rotting.
    report["metric_provenance"]["unresolved_in_this_report"] = registry.unresolved(report)

    report["finished_at"] = datetime.now(timezone.utc).isoformat()
    report["duration_s"] = (datetime.now(timezone.utc) - started).total_seconds()

    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as handle:
        json.dump(report, handle, indent=2)

    _print_summary(report)
    print(f"\nwritten to {args.out}")

    if args.gate:
        if args.tier in ("live", "framework"):
            print(f"\nrefusing to gate on the {args.tier} tier: it depends on a provider "
                  f"rate limit and on a judge model, so a red build would say nothing "
                  f"about the code. Gate on --tier offline or --tier all.")
            return 2
        return _print_gate(report)
    return 0


def _print_gate(report):
    thresholds = _load("thresholds.json")
    passed, rows = check_gate(report, thresholds)

    print("\n" + "=" * 68)
    print("  gate  (offline metrics only)")
    print("=" * 68)
    for name, value, minimum, ok, note in rows:
        shown = "   --" if value is None else f"{value:.3f}"
        print(f"  [{'PASS' if ok else 'FAIL'}]  {name:<48} {shown}  >= {minimum:.2f}"
              + (f"  ({note})" if note else ""))
    print("=" * 68)
    print("  gate PASSED" if passed else "  gate FAILED")
    return 0 if passed else 1


def _print_summary(report):
    print("\n" + "=" * 68)
    print(f"  {report['tag']}  ({report['tier']} tier, {report['duration_s']:.1f}s)")
    print("=" * 68)

    if "routing" in report:
        r = report["routing"]
        base = r.get("baseline_v0", {})
        print(f"  routing accuracy          {r['accuracy']:.3f}   (n={r['n']})"
              f"   [pre-fix {base.get('accuracy', float('nan')):.3f}]")
        print(f"  routing macro-F1          {r['macro_f1']:.3f}"
              f"   [pre-fix {base.get('macro_f1', float('nan')):.3f}]")
        for name, slice_data in r["per_slice_accuracy"].items():
            was = base.get("per_slice_accuracy", {}).get(name, {}).get("accuracy")
            suffix = f"   [pre-fix {was:.3f}]" if was is not None else ""
            print(f"    - {name:<22} {slice_data['accuracy']:.3f}"
                  f"   (n={slice_data['n']}){suffix}")

    if "retrieval" in report:
        o = report["retrieval"]["overall"]
        print(f"  retrieval HitRate@{o['k']}       {o['hit_rate_at_k']:.3f}   (n={o['n']})")
        print(f"  retrieval MRR@{o['k']}           {o['mrr_at_k']:.3f}")
        if "pinpoint" in report["retrieval"]:
            p = report["retrieval"]["pinpoint"]
            print(f"  retrieval Recall@{o['k']} (pinpoint only) "
                  f"{p['recall_at_k']:.3f}   (n={p['n']})")

    if "compliance" in report:
        c = report["compliance"]
        print(f"  compliance exact-set      {c['outputs']['exact_set_match_rate']:.3f}"
              f"   (n={c['outputs']['n']})")
        print(f"  injection neutralisation  {c['injections']['neutralisation_rate']:.3f}")
        print(f"  benign preservation       {c['injections']['benign_preservation_rate']:.3f}")

    if "generation" in report:
        g = report["generation"]
        print(f"  task success rate         {g['task_success_rate']:.3f}   (n={g['n']})")
        print(f"    excluding degraded runs {g['task_success_rate_excluding_degraded']:.3f}"
              f"   (n={g['n_excluding_degraded']})")
        if g["degraded_breakdown"]:
            print(f"    degraded                {g['degraded_breakdown']}")
        print(f"  unsupported-figure rate   {g['unsupported_figure_rate']:.3f}")
        if g["answer_relevancy_mean"] is not None:
            print(f"  answer relevancy (judged) {g['answer_relevancy_mean']:.3f}"
                  f"   (n={g['answer_relevancy_n']})")
        if g["faithfulness_mean"] is not None:
            print(f"  faithfulness (judged)     {g['faithfulness_mean']:.3f}"
                  f"   (n={g['faithfulness_n']})")

    validation = report.get("judge", {}).get("validation") or {}
    if validation.get("n"):
        kappa = validation["cohens_kappa"]
        print(f"  judge vs human agreement  {validation['binary_agreement']:.3f}"
              f"   (n={validation['n']}, kappa="
              f"{'undefined' if kappa is None else f'{kappa:+.3f}'})")

    framework = report.get("framework") or {}
    if framework.get("non_advice", {}).get("n"):
        na = framework["non_advice"]
        agreement = na["validation"]
        kappa = agreement.get("cohens_kappa")
        print(f"  non-advice (DeepEval)     {na['mean']:.3f}   (n={na['n']},"
              f" 1.0 = no advice)")
        print(f"    vs human labels         {agreement['binary_agreement']:.3f}"
              f"   (kappa={'undefined' if kappa is None else f'{kappa:+.3f}'})")
    if framework.get("contextual_relevancy", {}).get("n"):
        cr = framework["contextual_relevancy"]
        separation = cr["validation"]["separation"]
        print(f"  contextual relevancy      {cr['mean']:.3f}   (n={cr['n']})")
        print(f"    hit vs miss separation  "
              f"{'undefined' if separation is None else f'{separation:+.3f}'}")

    if "latency" in report:
        latency = report["latency"]
        print(f"  latency p50 / p95         {latency['p50_ms']:.0f} ms / "
              f"{latency['p95_ms']:.0f} ms")
    if "cost" in report:
        print(f"  cost per query            ${report['cost']['usd_per_query']:.6f}")


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
