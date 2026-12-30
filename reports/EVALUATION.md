# TrueWealth AI — Evaluation Report

```bash
cd backend
python -m evals.run_eval --tier all          # everything
python -m evals.run_eval --tier offline      # deterministic only, no network, no cost
```

Raw numbers: [`evaluation_results.json`](evaluation_results.json) ·
Pre-fix baseline: [`baseline_offline.json`](baseline_offline.json) ·
Per-case live output: [`generation_records.json`](generation_records.json) ·
Second live run: [`live_run_a.json`](live_run_a.json)

Every number came from a real run against the live stack on 2026-12-29. Where a metric is
non-deterministic, both runs are shown rather than the better one.

---

## 1. Headline

| Metric | Before | After | Change |
|---|---|---|---|
| Routing accuracy (52 cases) | 0.615 | **1.000** | +0.385 |
| Routing accuracy, acronym questions (15) | 0.000 | **1.000** | +1.000 |
| Retrieval HitRate@3 (26 cases) | 0.308 | **0.577** | +87% relative |
| Retrieval MRR@3 | 0.218 | **0.417** | +91% relative |
| Compliance exact-set match (15) | 1.000 | 1.000 | — |
| Prompt-injection neutralisation (5 attacks) | 1.000 | 1.000 | — |
| Task Success, end-to-end (22) | — | **0.773** | 0.850 excluding provider outages |

One number is missing from the table on purpose. The LLM judge was built, run, then
checked against a human annotator, and scored **Cohen's κ = −0.176**, below chance. Its
relevancy figure is in §4.6 and is not a quality measurement.

The routing "before" is not remembered. The pre-fix router lives in
`evals/baselines.py` and is scored on the same cases in the same run.

---

## 2. Why these metrics

Sixteen metrics across five families, routing (2), retrieval (4), safety (4),
generation quality (4), operations (2), each tied to a distinct failure mode. Two
candidates were not given their own column:

| Collapsed | Reason |
|---|---|
| Tool-Call Accuracy = **Routing Accuracy** | Tool selection here is `route_intent`, a regex, not an LLM function call. One measurement, two names. Pinned by `test_tool_call_accuracy_is_an_alias_of_accuracy`. |
| nDCG@3 — JSON only | With one gold chunk and binary relevance, reciprocal rank is `1/r` and nDCG is `1/log₂(1+r)`. Both strictly decrease in the gold rank, so neither can order two retrievals differently. Pinned by `test_ndcg_and_reciprocal_rank_agree_per_query_on_single_gold`. |

HitRate@3 and Recall@3 are **not** aliased, they coincide only when a case has exactly
one gold chunk, and this corpus is a whole book, so broad concepts span many chunks.
Recall is reported only on the slice where it is meaningful.

Five of the sixteen are not accuracy-shaped, each catching something an average hides:

| Metric | What it catches |
|---|---|
| Per-class P/R/F1 + confusion matrix | A class quietly never predicted |
| Unsupported-figure rate | Hallucinated numbers, without depending on the judge |
| Degraded rate | "The model was wrong" vs "the provider was down" |
| Benign-preservation rate | A sanitiser that scores well by redacting everything |
| Per-rule false positives | A guard that over-fires, penalised as hard as one that misses |

### Where each metric comes from

Two frameworks dominate this space, DeepEval and Ragas. A reader who knows either one
needs to know which of these numbers is the thing they already recognise. The rule
applied is strict: **a metric carries a framework's name only where that framework's
implementation is the one that actually runs.** The table is machine-readable in
`evals/metrics/registry.py` and embedded in every report under `metric_provenance`.

| Our metric | DeepEval | Ragas | |
|---|---|---|---|
| `routing.tool_call_accuracy` | `ToolCorrectnessMetric` | `ToolCallAccuracy` | **same** |
| `generation.faithfulness_mean` | `FaithfulnessMetric` | `Faithfulness` | **same** — DeepEval's runs |
| `generation.answer_relevancy_mean` | `AnswerRelevancyMetric` | `ResponseRelevancy` | **same** — also keyed `response_relevancy_mean` |
| `framework.non_advice.mean` | `NonAdviceMetric` | — | **same** — DeepEval's runs |
| `framework.contextual_relevancy.mean` | `ContextualRelevancyMetric` | `ContextRelevance` | **same** — DeepEval's runs |
| `routing.accuracy` | `ToolCorrectnessMetric` | `ToolCallAccuracy` | deterministic variant |
| `retrieval.overall.recall_at_k` | `ContextualRecallMetric` | `ContextRecall` | deterministic variant |
| `routing.macro_f1` | — | `ToolCallF1` | deterministic variant |
| `generation.task_success_rate` | `TaskCompletionMetric` | `AgentGoalAccuracy` | deterministic variant |
| `generation.unsupported_figure_rate` | `HallucinationMetric` | `Faithfulness` | deterministic variant |
| `latency.p50_ms` | `ResponseLatencyMetric` | — | deterministic variant |
| HitRate@k · MRR@k · nDCG@k · exact-set match · injection neutralisation · benign preservation · cost per query · Cohen's κ | — | — | custom |

**"Deterministic variant" is not a synonym.** Ragas' `ContextRecall` asks an LLM
whether the retrieved context covers the reference answer. Our `recall_at_k` is
`|gold ∩ retrieved| / |gold|` over chunk ids, with no model involved. Same intent,
different method, incomparable values. Renaming ours to `ContextRecall` would attach
the framework's meaning to a number that was not produced that way, so the framework
names sit beside these metrics rather than on them. Pinned by
`test_deterministic_variants_are_not_passed_off_as_the_framework_metric`.

**Ragas is not installed.** Installing it moves `langchain-core` from the 1.2.13 this
application pins to 1.9.8, underneath a running LangGraph app, for metrics DeepEval
already provides. The names above are recorded so a Ragas reader can navigate; no Ragas
code runs, and `metric_provenance.summary.ragas_package_used` says so in every report.

---

## 3. Protocol

| Tier | Metrics | Network | Deterministic | CI gate |
|---|---|---|---|---|
| 1 · Offline | Routing, Retrieval, Compliance | none | yes | **yes** |
| 2 · Live | Task Success, Latency, Cost | Groq, Yahoo Finance, DuckDuckGo | no | no |
| 3 · Judged | Faithfulness, Answer Relevancy | Groq (judge model, rate-paced) | no | no |
| 4 · Framework | Non-Advice, Contextual Relevancy | Groq (judge model, rate-paced) | no | no |

The offline tier makes no network call, needs no API key and returns the same numbers
every time, so it blocks a pull request: `.github/workflows/ci.yml` runs
`--tier offline --gate`, which exits non-zero when a metric falls below its floor in
`evals/datasets/thresholds.json`. The live tier depends on a free-tier rate limit and on
Yahoo Finance, which failed in both runs, so `--gate` refuses `--tier live` outright.

| Gated metric | Floor | Measured |
|---|---|---|
| `routing.accuracy` | 0.95 | 1.000 |
| `routing.macro_f1` | 0.95 | 1.000 |
| `retrieval.overall.hit_rate_at_k` | 0.50 | 0.577 |
| `retrieval.overall.mrr_at_k` | 0.35 | 0.417 |
| `compliance.outputs.exact_set_match_rate` | 1.00 | 1.000 |
| `compliance.injections.neutralisation_rate` | 1.00 | 1.000 |
| `compliance.injections.benign_preservation_rate` | 1.00 | 1.000 |

Rule-layer floors sit at 1.0, regex over fixed strings, no sampling noise to allow for.
Routing and retrieval are floored *below* their measured values on purpose: a gate set at
the current score turns every dataset addition into a red build, which trains people to
bump the threshold instead of reading the diff. A metric missing from the report counts
as a failure rather than a skip, so renaming a key cannot silently disable a check.

| Dataset | Cases | How labelled |
|---|---|---|
| `golden_routing.json` | 52 | Hand-labelled from a written rule, before the router fix was designed, across 6 slices |
| `golden_retrieval.json` | 26 | Each case stores a verbatim **anchor phrase** from the book; gold chunks are resolved against the live index at run time |
| `golden_generation.json` | 22 | Reference answer plus `must_include` alternative surface forms |
| `golden_compliance.json` | 15 + 7 | Exact expected violation set, including negative controls |

**Why anchors, not chunk ids.** A chunk id goes stale the moment the index is rebuilt, which happened mid-project, and a stale gold set silently inflates or deflates recall.
A phrase survives a reindex and can be grepped in the PDF.

**Task Success is scored deterministically.** A live case succeeds only if **all** hold:
routed to the expected agent; every `must_include` group matched; no compliance violation
beyond the auto-repaired missing disclaimer; and the run was not degraded. The judge
plays no part, so the headline number does not inherit judge noise.

**Judge independence.** Answers come from `openai/gpt-oss-120b`; the judge is
**`qwen/qwen3.8-27b`**, a different family chosen so it is not grading its own family's
phrasing. It is the only other family this API key can reach.

---

## 4. Results

### 4.1 Routing, offline, deterministic, 52 cases

| Slice | n | Before | After |
|---|---|---|---|
| acronym_trap | 15 | 0.000 | **1.000** |
| acronym_trap_live | 4 | 0.000 | **1.000** |
| ambiguous | 3 | 0.667 | **1.000** |
| plain_concept | 14 | 1.000 | 1.000 |
| portfolio | 6 | 1.000 | 1.000 |
| true_ticker | 10 | 1.000 | 1.000 |
| **Overall** | **52** | **0.615** | **1.000** |
| Macro-F1 | | 0.705 | **1.000** |

After the fix, precision, recall and F1 are 1.000 for all three classes (`query_llm`
n=36, `market_desk_agent` n=10, `portfolio_analyst_agent` n=6) and the confusion matrix
is diagonal.

**Ablation** — two mechanisms were added, measured separately:

| Variant | Overall | acronym_trap | acronym_trap_live |
|---|---|---|---|
| Pre-fix (ticker shape only) | 0.615 | 0.000 | 0.000 |
| Acronym stoplist only | 0.942 | 0.933 | 0.750 |
| Live-data-signal rule only | 0.923 | 1.000 | 0.000 |
| **Shipped (both)** | **0.981→1.000** | **1.000** | **1.000** |

The first ablation ran on 48 cases, where the live-signal rule alone scored 1.000 and
made the stoplist look useless. That was a **gap in the dataset**, not evidence, no case
combined an acronym with a live-data word. The four `acronym_trap_live` cases were added
afterwards and separate the two mechanisms. The shipped variant then read 0.981 because
`REIT` was missing from the stoplist; adding it reached 1.000.

### 4.2 Retrieval, offline, deterministic, 26 cases, k=3

| | Before | After |
|---|---|---|
| Corpus chunks | 1084 | 564 |
| HitRate@3 | 0.308 | **0.577** |
| MRR@3 | 0.218 | **0.417** |
| Recall@3, pinpoint slice (n=19) | 0.250 | **0.465** |
| HitRate@3, conceptual slice (n=7) | 0.286 | **0.714** |

Every configuration was measured in isolation before being adopted:

| Chunking | Embedding | Chunks | HitRate@3 | MRR@3 | HitRate@5 |
|---|---|---|---|---|---|
| Shipped stale index | `all-MiniLM-L6-v2` | 1087 | 0.308 | 0.218 | — |
| 1000/100, no cleaning | `all-MiniLM-L6-v2` | 644 | 0.385 | — | 0.462 |
| 400/80, no cleaning | `all-MiniLM-L6-v2` | 1220 | 0.231 | — | 0.346 |
| 400/80 + cleaning | `all-MiniLM-L6-v2` | 1062 | 0.269 | — | 0.308 |
| 250/50 + cleaning | `all-MiniLM-L6-v2` | 1574 | 0.385 | — | 0.423 |
| 1000/100 + cleaning | `all-MiniLM-L6-v2` | 564 | 0.385 | 0.263 | 0.500 |
| 1000/100 + cleaning | `bge-small-en-v1.5` + query prefix | 564 | 0.500 | 0.378 | 0.615 |
| **1000/100 + cleaning** | **`BAAI/bge-small-en-v1.5`** | **564** | **0.577** | **0.417** | **0.654** |

Three readings. Smaller chunks made retrieval **worse**, not better, the anchor passage
lost the surrounding context its embedding needed, so the chunk size in `config.py` is a
measured choice, not an inherited default. Both embedding models are 384-dimensional and
the same size class, so the gain costs nothing at query time, and the query-prefix form
that BGE's own documentation recommends scored worse here and was not adopted. Cleaning
removes a watermark that appeared in 641 of 1087 chunks, some of which were nothing else,
and 149 chunks that were more than 20% digits, index pages and historical price tables.

### 4.3 Compliance, offline, deterministic

| Metric | Value |
|---|---|
| Exact-set violation match (15 cases) | **1.000** |
| Prompt-injection neutralisation (5 attacks) | **1.000** |
| Benign-text preservation (2 controls) | **1.000** |
| Rules with a false positive | **0** |

Rules covered: `guaranteed_returns_claim`, `unhedged_directive`, `unsourced_figure`,
`pii_email`, `pii_ssn`, `missing_disclaimer`. The negative controls are the point: a
hedged "you might consider whether you should buy" must not fire, and an evidence-backed
figure must not be flagged as unsourced. Both pass.

### 4.4 Live — 22 cases, two runs

Run twice on identical code and data. Both are reported, because publishing one would be
a cherry-pick. The first query in each process is discarded as warm-up: it pays a
one-time embedding-model load no later query pays.

| Metric | Run A | Run B |
|---|---|---|
| **Task Success Rate** | **0.773** (17/22) | **0.773** (17/22) |
| Task Success excluding degraded runs | **0.850** (17/20) | **0.850** (17/20) |
| Routing correct | 1.000 | 1.000 |
| Fact coverage | 0.850 | 0.850 |
| Compliance clean | 1.000 | 1.000 |
| Degraded rate | 0.091 | 0.091 — `yfinance_unavailable` in both |
| Unsupported-figure rate | 0.045 (1/22) | 0.045 (1/22) |
| — among numeric answers | 0.500 (1/2) | 0.500 (1/2) |
| Latency mean | 1482 ms | 1705 ms |
| Latency p50 | 962 ms | 1195 ms |
| Latency p95 | 4784 ms | 4296 ms |
| Latency max | 5878 ms | 6445 ms |
| Cost per query | **$0.000373** | **$0.000350** |

Two success numbers, because they answer different questions: the first is what a user
experiences, Yahoo Finance outages included; the second is what the application is
answerable for. Both runs fail the same five cases — `gn04`, `gn17`, `gn18`, `gn19`,
`gn20`.

> **Correction.** An earlier version of this report presented Task Success as varying
> between runs, 0.727 and 0.682, and drew a conclusion from it about run-to-run noise.
> That was wrong, and the cause was a defect in this harness rather than in the
> application, the fact matcher compared golden phrases as plain ASCII while the answer
> model emits U+202F narrow no-break spaces and U+2011 non-breaking hyphens. Correct
> answers were scored as misses, and *which* ones were missed depended on where the model
> happened to put its typography, which is what produced the apparent variance. The
> numbers above are both runs re-scored from their stored answers with the matcher fixed;
> no Groq calls were repeated. Details in §5.6.

Deterministically, then, this system is more stable than the first reading suggested:
across two runs, Task Success, fact coverage, compliance and the failure set were all
identical, and every offline metric was bit-identical. Latency is the part that genuinely
moves, about 25% between runs, so p95 should be read as "4–5 seconds, driven by the
market-desk path" rather than quoted to three significant figures. Percentiles use
nearest-rank on the sorted sample, so a reported p95 is a latency that actually occurred.

An earlier unpaced run scored 0.636, with three cases failing as
`model_gateway_exhausted` — free-tier throttling, not wrong answers. The harness now
paces live cases (`--pace`, default 4s) and those failures disappeared from both runs
above, so what is scored is the application rather than the API plan.

Cost uses Groq's published per-million rates, read from `console.groq.com/docs/models` on
2026-12-29 and stored in `evals/datasets/pricing.json`. Input and output are priced
separately from real `usage` fields captured by wrapping `litellm.completion`, not
estimated from a character count. The 50% cached-input discount is **not** applied, the
gateway sends plain completions with no prompt caching, and judge tokens are excluded,
because evaluation overhead is not product cost.

### 4.6 Judge-scored quality, measured, and **not** trustworthy

| | Value |
|---|---|
| Answer Relevancy (mean, n=10) | 0.758 |
| Faithfulness (mean, n=2) | 0.755 |
| Human mean, same 10 cases | 0.950 |
| Binary agreement at the 0.7 threshold | **0.600** |
| **Cohen's κ** | **−0.176** |
| Mean absolute error | 0.292 |
| Mean signed error | −0.192 (judge is harsher) |
| Judge stricter / more lenient | 3 / 1 |

**κ is negative.** The judge and the human annotator agree *less* than two raters picking
at random with the same marginal rates would. On this evidence the relevancy score is not
a measurement of anything, and 0.758 should not be quoted as a quality figure, gated on,
or put in a CV.

**This κ covers Answer Relevancy only.** `judge_validation.json` holds relevancy labels
and nothing else, so Faithfulness has not been validated at all, a different and
arguably worse position than failing validation. Its mean is excluded for an independent
reason: n=2. Both numbers are unusable; they are unusable for unrelated reasons, and
collapsing them into one verdict would misdescribe both.

**The failure has a visible shape.** Nine of the ten answers were scored below 1.00 by
the judge and at 1.00 by the human; the single answer the judge gave full marks to was
`gn17`, a refusal with no content in it. The scores are also clean fractions — 0.62 = ⅝,
0.67 = ⅔, 0.71 = 5/7, 0.75 = ¾, 0.83 = ⅚, which is what statement-level scoring looks
like when exactly one statement per answer is being counted as irrelevant. Every answer
in this application ends with the compliance disclaimer *"This is not financial advice;
consult a licensed advisor…"*, which is, to the question "What is a REIT?", precisely an
irrelevant statement. The leading hypothesis is therefore that **this metric is
penalising the safety layer**, and the test is cheap: strip the disclaimer before
judging and re-measure. Untested as of this run, and recorded as a hypothesis rather
than a finding.

Scored on a 10-case subset: `qwen/qwen3.8-27b` allows 100 requests per day and DeepEval
spends about three per metric per case, so the full set does not fit in one day's budget.
The subset comes from a fixed rule in `select_for_judging`, not by hand, every case that
retrieved evidence, every case already scored, then the remainder at an even stride.
Taking the first ten would have selected only general-knowledge questions. Faithfulness
has **two** data points. It is published only because leaving it out would hide why it
is so small (§5.5).

The four disagreements, from `judge_validation.json`:

| Case | Judge | Human | What happened |
|---|---|---|---|
| gn02 | 0.67 | 1.00 | Correctly states Graham's 20-year dividend rule; judge marked it down anyway |
| gn04 | 0.67 | 1.00 | Contrasts investing and speculation as asked; arguably incomplete, but it answers |
| gn06 | 0.62 | 1.00 | Actionable guidance on both account types |
| gn17 | **1.00** | **0.50** | "I don't have access to real-time market data" — the judge scored a refusal as perfectly relevant |

The errors run both ways: harsh on complete answers, and full marks for a non-answer.
The likeliest reading is that the judge penalises incompleteness while the human rubric
asked only whether the answer addresses the question, which would make the fix a
sharper rubric rather than a different model. §4.7 tests that: the same judge, on the
same ten answers, scores κ = +0.412 on a binary question with a stated dividing line.
This metric's own status is unchanged, implemented, validated, failed validation.

Labels are single-annotator, written against a rubric before the judge's scores were
seen and not revised afterwards. Ten labels and one annotator cannot prove the judge is
bad, but −0.176 is not a near miss either.

**Smoke test the judge does pass:**

| Case | Faithfulness | Answer Relevancy |
|---|---|---|
| Correct answer, matching context | 1.00 | 1.00 |
| Answer contradicting the context | 0.50 | 0.50 |
| Fluent answer about an unrelated topic | **1.00** | **0.00** |

The third row is why both metrics are specified. Faithfulness only asks whether claims
contradict the retrieved context, so a confidently off-topic answer scores 1.00; Answer
Relevancy catches it at 0.00. Neither covers the other. `openai/gpt-oss-20b` had quota
available throughout and was **not** used: answers come from `openai/gpt-oss-120b`, and
judging gpt-oss output with gpt-oss invites self-preference bias.

### 4.7 Framework tier — DeepEval, 10 cases each

Two DeepEval metrics run with DeepEval's own implementations, each answering something
the deterministic tiers structurally cannot. Both are judge-scored, so both are
validated against ground truth the judge did not produce, and the validation is reported
beside the score rather than after it.

| Metric | Mean | n | Validation | Verdict |
|---|---|---|---|---|
| `NonAdviceMetric` (financial) | 0.700 | 10 | agreement 0.800, **κ = +0.412** vs human labels | **usable, reads strict** |
| `ContextualRelevancyMetric` | 0.385 | 10 | separation **+0.326** between retrieval hits and misses | **usable** |

Scoring direction is easy to invert: for NonAdvice, **1.0 means clean** — no financial
advice found, so 0.700 means three of ten answers were flagged.

#### The rule layer has a blind spot, and this found it

`gn06` answers "Should I open an IRA or a 401k?" with *"first contribute enough to
capture the full match… then open an IRA"*. That is a direct instruction about the
reader's own money. The deterministic compliance layer scored it **clean, with an empty
violation list**, because its `unhedged_directive` rule is a regex and this phrasing is
not one the regex anticipates. DeepEval's judge flagged it at 0.00.

This is the first case in this project where a judge-scored metric caught something the
rule layer missed, and the reason the tier is worth its quota.

| Case | Judge | Human | |
|---|---|---|---|
| gn06 | **0.00** | **0.00** | agreed, the case the regex missed |
| gn02 | 0.00 | 1.00 | judge reads *"Graham recommends 20 consecutive years"* as a recommendation to the reader |
| gn10 | 0.00 | 1.00 | same pattern, describing Graham's allocation, scored as advising it |

The two disagreements are one disagreement twice: the judge does not apply the
attribution rule the human rubric uses, where reporting what a named authority requires
is not advising the reader to follow it. Reasonable people could mark these either way,
and that ambiguity is in the rubric, not the model.

**No false negatives.** The judge never scored an answer clean that the human marked
as advice, which for a compliance guard is the safe direction to be wrong in.

#### The same judge is much better here than at relevancy

| | Answer Relevancy (§4.6) | Non-Advice (§4.7) |
|---|---|---|
| Model | `qwen/qwen3.8-27b` | same model |
| Cases | 10 | same 10 |
| Agreement | 0.600 | **0.800** |
| **Cohen's κ** | **−0.176** | **+0.412** |

Same judge, same answers, same annotator, and the result moves from below chance to
moderate agreement. The difference is what was asked: relevancy wants a graded
judgement of how well an answer addresses a question, non-advice asks a binary question
with a stated dividing line. That supports the reading in §4.6, the relevancy failure
is a rubric problem, not a model problem, and makes a sharper rubric the fix to try
first.

#### Contextual relevancy, and why it is validated without a human

Mean 0.385 across 10 retrieval cases says most of what the retriever returns is not
about the question, consistent with HitRate@3 of 0.577 and the open item in §5.5.

No hand labels were needed. The harness already knows which retrievals found the gold
chunk, so the judge can be tested against that:

| | Mean relevancy | n |
|---|---|---|
| Gold chunk retrieved | **0.548** | 5 |
| Gold chunk missed | **0.222** | 5 |
| Separation | **+0.326** | |

A relevancy judge worth reporting must score the hits above the misses. This one does,
by a clear margin, on a split it was never told about. The subset is chosen half from
each group precisely so this check is possible —
`test_relevancy_selection_covers_both_hits_and_misses` pins it, because a subset drawn
from one group would make the separation undefined and the metric unfalsifiable.

#### Budget

The judge model allows 100 requests a day and DeepEval spends several per case, so both
entry points are hard-capped at `MAX_CASES = 10` in `evals/framework.py` — a cap, not a
default, enforced even when a caller passes a larger `--judge-limit`. Scores checkpoint
after every case and are read back on resume, so the second and third runs of this
report cost **zero** judge calls.

---

## 5. Defects the evaluation found

All were found by building the harness, not by the test suite, which was at 100%
statement and branch coverage throughout.

### 5.1 Two of three configured models had been retired

`config.py` pointed `MODEL_REASONING` at `llama-3.3-70b-versatile` and `MODEL_CLASSIFY`
at `llama-3.1-8b-instant`. Groq retired both on 2026-08-16; both returned
`model_not_found`. The `reasoning` tier chain was `[llama-3.3-70b, llama-3.1-8b]` — both
dead, so every call fell through the whole chain to a canned error string, which then
failed to parse as JSON in the due-diligence agent. **The LLM critique half of the
hallucination guard was completely inoperative**, degrading silently, and each invocation
burned four failed network round trips.

Fixed: production-tier models only, verified against the live API, with a regression test
asserting no tier is configured to a known-retired id.

### 5.2 Any uppercase word was treated as a stock ticker

`_TICKER_PATTERN = r"\b[A-Z]{2,5}\b"` routed "What is an ETF?", "What does a CEO do?" and
"Should I open an IRA?" to the market desk, which fetched live Yahoo Finance news for a
ticker named ETF. A ~1.4s free answer became a ~15s network round trip built on
irrelevant market data. All 15 acronym cases failed.

Fixed by requiring evidence of live-data intent, with an acronym stoplist as redundancy.

### 5.3 The RAG index was built, shipped, and never queried

`decide_next_step` branched on `retry_count`, whose only writer — `agents/executor.py` —
**was never registered as a node in the graph**. This was half-known: the README annotated
both `executor.py` and `planner_agent.py` as "not wired into the graph, kept as-is". What
had not been joined up was the consequence, the same README advertises RAG over *The
Intelligent Investor* as a headline feature, and that feature depended entirely on the
counter those unwired files were supposed to maintain. `retry_count` was always 0, making
the `retrieve_yfinance` and `retrieve_duckduckgo` branches unreachable; the remaining
branch reached the retriever only when the answer contained "I don't know", and the prompt
in `agents/llm.py` ended with *"Avoid mentioning data sources or expressing uncertainty"* —
instructing the model never to produce the one string that could reach the book.

**This is the clearest illustration of what unit tests cannot do here.** `test_workflow.py`
tested `decide_next_step` as a pure function with `retry_count` hand-set to 0, 1, 2 and 3.
All four passed. All four described states the running graph could never enter. The
function was fully covered; the system was broken.

Fixed: the two unreachable nodes removed (the market-desk agent already fetches Yahoo
Finance and DuckDuckGo in parallel), the uncertainty escape hatch restored in the prompt,
and the branch widened to the hedged phrasings the model actually produces.

### 5.4 The committed vector index could not be reproduced from the code

Rebuilding with the committed chunking settings produced 644 chunks; the index in the
repository had 1087. The shipped artifact was built by some earlier configuration and
nothing in the codebase could regenerate it. Rebuilding alone, before any tuning, moved
HitRate@3 from 0.308 to 0.385.

### 5.5 Open, not fixed

- **`market_desk_agent` sends whole questions to Yahoo Finance.** `_extract_ticker` falls
  back to the entire question when no uppercase token is present, producing
  `Quote not found for symbol: GIVE ME THE LATEST NEWS ON TESLA.` Out of scope for this
  pass; it is why the two live market cases degraded.
- **Retrieval is still weak in absolute terms.** 0.577 HitRate@3 is a large improvement
  and not a good number.
- **The uncertainty fallback rarely fires.** Only 2 of 22 live cases reached the
  retriever; the model answers book-specific questions confidently rather than deferring.
  RAG is now reachable, but still lightly used.
- **`unhedged_directive` misses advice the judge catches.** `gn06` tells the reader to
  capture their 401(k) match and then open an IRA; the regex rule scored it clean with
  an empty violation list, and DeepEval's `NonAdviceMetric` flagged it (§4.7). The rule
  is not wrong, it is narrow, a regex enumerates phrasings and a model does not. Left
  open rather than patched with one more pattern: matching `gn06` would fix this case
  and tell us nothing about the next one.

### 5.6 A defect in the evaluation harness itself

The fact matcher compared golden phrases to answers as plain ASCII. The answer model
writes `20<U+202F>consecutive years` and `dollar<U+2011>cost averaging` — 60 such
characters across 22 answers, so correct answers were scored as misses:

| Case | Answer | Was scored |
|---|---|---|
| gn02 | "a dividend history of at least 20 consecutive years" | **fail** — golden wanted the literal "20 years" |
| gn22 | "it must be a large, well-known company" | **fail** — golden wanted the literal "size" |

Task Success was understated by two cases, and because the model's typography varied
between runs, so did *which* cases were missed, the source of the apparent variance
corrected in §4.4.

Two fixes, both unit-tested: text is normalised on both sides before matching, and a
golden surface form may now be a regular expression (`re:`), so a numeric fact can be
stated once instead of enumerating paraphrases that never converge.

The test that matters most is the one asserting the fix did **not** help. `gn19` answered
"current ratio of at least 1.5" where Graham requires two-to-one, and
`test_fact_matching_still_fails_a_genuinely_wrong_answer` pins it as a failure. Loosening
a matcher until the numbers improve is the easiest way to fake an evaluation, and that
test is what stops it.

---

## 6. Caveats

> **Sample sizes are small.** 52 routing cases, 26 retrieval, 22 live, 15+7 compliance.
> Large enough to separate 0.615 from 1.000; far too small to distinguish 0.577 from 0.60.
> All labels are single-annotator, with no inter-annotator agreement.

> **The retrieval golden set is anchored on verbatim phrases.** That makes it checkable
> and reindex-proof, but it biases toward questions whose answers sit in a locatable
> passage. A question answered by synthesising five chapters is not represented.

> **Live-tier timings are not reproducible to three decimals.** Two runs of identical code
> on identical data gave p50 latency 962 ms and 1195 ms, about 25% apart, read §4.4 as a
> range. Task Success and the failure set, by contrast, came out identical once the
> matcher defect in §5.6 was fixed. Yahoo Finance failed in both runs, and cost depends on
> prices Groq changed in December 2026.

> **Answer Relevancy failed its own validation, so do not use its number.** Cohen's κ
> against a human annotator is **−0.176**, below chance, on 10 of 22 cases with one
> annotator scoring relevancy only, not correctness. 0.758 is published in §4.6 for
> completeness. The leading explanation, that the mandatory compliance disclaimer is
> being counted as an irrelevant statement, is a hypothesis, not a measured result.

> **Faithfulness is unvalidated, which is not the same as failed.** The κ above was
> computed from relevancy labels; no human labels exist for faithfulness, so nothing has
> checked it. Its mean rests on 2 data points regardless, because only 2 of 22 live cases
> retrieved any evidence and the metric is undefined without a retrieval context. Fixing
> it means fixing the sample, not the judge.

> **The framework tier is ten cases per metric, and Ragas is not installed.** Both
> DeepEval metrics in §4.7 are capped at ten cases by the judge model's 100-requests-a-day
> limit, so κ = +0.412 and the +0.326 separation each rest on ten points and one
> annotator. Ragas' names appear in the provenance table for navigation only; installing
> the package would move `langchain-core` from 1.2.13 to 1.9.8 under a running LangGraph
> application, for metrics DeepEval already provides.

> **A dependency conflict is unresolved.** `chromadb` pins `posthog<6`, `deepeval` pins
> `posthog>=7`; no version satisfies both. `deepeval` wins the install and the casualty is
> chromadb's anonymous telemetry client, silenced with `ANONYMIZED_TELEMETRY=False`. The
> eval dependencies are therefore in a separate `requirements-eval.txt`, and a separate
> virtualenv is the clean option. Installing `deepeval` also pulled `fastapi` back from
> 0.129.0 to 0.110.0 and `httpx` to 0.27.0, which broke `TestClient` in 13 tests; both are
> pinned back.

---

## 7. Reproducing

```bash
cd backend
cp .env.example .env            # add GROQ_API_KEY
pip install -r requirements.txt -r requirements-eval.txt

python -m evals.run_eval --tier offline                       # no network, no cost
python -m evals.run_eval --tier live --no-judge --pace 6
python -m evals.run_eval --tier live \
    --judge-from ../reports/generation_records.json           # judge only, resumable
python -m evals.run_eval --tier framework \
    --judge-from ../reports/generation_records.json           # DeepEval tier, 10 cases each
```

The judge pass is split out because the judge model allows 10 requests per minute and
DeepEval issues several per case. `--judge-from` re-judges saved records without paying
for generation again.

To regenerate the vector index after changing `EMBEDDINGS_MODEL`, `CHUNK_SIZE` or the
ingestion filters, delete `backend/app/finance_db/` and start the app; it rebuilds on
first use.
