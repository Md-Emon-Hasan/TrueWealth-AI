# **TrueWealth AI: Your AI-Powered Financial Strategist**

<p align="center">
  <a href="https://www.python.org/"><img src="https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python"></a>
  <a href="https://fastapi.tiangolo.com/"><img src="https://img.shields.io/badge/FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white" alt="FastAPI"></a>
  <a href="https://langchain.com/"><img src="https://img.shields.io/badge/LangChain-1C3C3C?style=for-the-badge&logo=langchain&logoColor=white" alt="LangChain"></a>
  <a href="https://langchain-ai.github.io/langgraph/"><img src="https://img.shields.io/badge/LangGraph-2C3E50?style=for-the-badge&logoColor=white" alt="LangGraph"></a>
  <a href="https://groq.com/"><img src="https://img.shields.io/badge/Groq-f55036?style=for-the-badge&logoColor=white" alt="Groq"></a>
  <a href="https://www.litellm.ai/"><img src="https://img.shields.io/badge/LiteLLM-1a1a2e?style=for-the-badge&logoColor=white" alt="LiteLLM"></a>
</p>

<p align="center">
  <a href="https://huggingface.co/"><img src="https://img.shields.io/badge/%F0%9F%A4%97%20Hugging%20Face-FFD21E?style=for-the-badge&logoColor=white" alt="Hugging Face"></a>
  <a href="https://www.trychroma.com/"><img src="https://img.shields.io/badge/ChromaDB-0052cc?style=for-the-badge&logoColor=white" alt="ChromaDB"></a>
  <a href="https://scikit-learn.org/"><img src="https://img.shields.io/badge/scikit--learn-F7931E?style=for-the-badge&logo=scikit-learn&logoColor=white" alt="Scikit-learn"></a>
  <a href="https://pandas.pydata.org/"><img src="https://img.shields.io/badge/Pandas-150458?style=for-the-badge&logo=pandas&logoColor=white" alt="Pandas"></a>
  <a href="https://numpy.org/"><img src="https://img.shields.io/badge/NumPy-013243?style=for-the-badge&logo=numpy&logoColor=white" alt="NumPy"></a>
  <a href="https://www.sqlite.org/"><img src="https://img.shields.io/badge/SQLite-003B57?style=for-the-badge&logo=sqlite&logoColor=white" alt="SQLite"></a>
  <a href="https://sqlmodel.tiangolo.com/"><img src="https://img.shields.io/badge/SQLModel-e92063?style=for-the-badge&logoColor=white" alt="SQLModel"></a>
</p>

<p align="center">
  <a href="https://react.dev/"><img src="https://img.shields.io/badge/React_19-20232A?style=for-the-badge&logo=react&logoColor=61DAFB" alt="React"></a>
  <a href="https://tailwindcss.com/"><img src="https://img.shields.io/badge/Tailwind_CSS-38B2AC?style=for-the-badge&logo=tailwind-css&logoColor=white" alt="Tailwind"></a>
  <a href="https://www.docker.com/"><img src="https://img.shields.io/badge/Docker-2496ED?style=for-the-badge&logo=docker&logoColor=white" alt="Docker"></a>
</p>


**TrueWealth AI** is an AI financial advisor you can chat with the way you'd talk to a human one. Ask about a stock price, your portfolio's risk, or a general investing question and get a clear answer in about a second. Every answer is checked against its own evidence and screened for compliance, no guaranteed-return promises, no unhedged "buy this now", no personal data echoed back, before it reaches you. Anything the system itself judges risky is held back for a human advisor to approve.

Under the surface: a **LangGraph multi-agent workflow** (Retriever, Generator, Market Desk, Portfolio Analyst, Due Diligence, Compliance Officer, News, Web Search, Memory) over **Groq-hosted GPT-OSS models behind a LiteLLM gateway**, **RAG over ChromaDB with BGE embeddings**, genuine pandas/numpy portfolio risk maths, and a human-in-the-loop review queue, served by a **FastAPI** backend and a **React + Tailwind** UI, fully **Dockerized**. The most recent round of work was driven by a measured evaluation harness rather than intuition: question routing went from roughly two-thirds correct to perfect, retrieval improved **87% relative**, and four silent production defects surfaced that a 100%-coverage test suite had not. Numbers and method: [**Evaluation**](#evaluation) · [full report](reports/EVALUATION.md).


<div align="center">
  <video src="https://github.com/user-attachments/assets/ce941c51-aa8e-47b3-8124-02d1b21bd9b7" width="100%" controls>
    Your browser does not support the video tag.
  </video>
</div>
<hr>
<div align="center">
  <img src="demo.png" alt="BookSage-AI" width="100%">
</div>
<hr>
<div align="center">
  <img src="demo-1.png" alt="BookSage-AI" width="100%">
</div>

---

## **Live Demo**

Try the real-time TrueWealth AI: [**TrueWealth AI – Click Here**](https://truewealth-ai.onrender.com/)

---

## **Features & Functionalities**
|  Step |  Feature                                     |  Tech Stack / Tool Used                                                    |
| ------ | ---------------------------------------------- | ---------------------------------------------------------------------------- |
|   1  |  **LLM-based Financial Query Understanding** | **Groq** + **GPT-OSS-120B**                                                  |
|    2 |  **Professional Tone Personalization**        | **Prompt Engineering** + **Advisor Persona Templates**                       |
|  3   | **RAG-based Financial Answering**           | **LangChain** + **ChromaDB** + **Sentence Transformers**                     |
|  4   |  **Financial Document Retriever Agent**      | **RetrieverAgent** + **Vector Store Search**, cached by index version        |
|  5  | **Answer Generator Agent**                  | **GeneratorAgent** (LLM-based factual + professional financial style)        |
|  6 | **Financial News Retrieval Agent**          | **YahooFinanceNewsTool** (requires the `yfinance` package, see Limitations) |
|  7   | **Web Search Agent (Fallback)**             | **DuckDuckGo Search Tool** (via `ddgs`, see Limitations)                     |
|  8  |  **Deterministic Query Routing**             | Regex-based portfolio/market/general classifier, zero LLM calls              |
|  9  |  **Intelligent Tool Routing & Fallback**     | Conditional branching in the LangGraph StateGraph                            |
|   10  | **Short-Term + Long-Term Conversational Memory** | Recency buffer + SQLite rehydration on restart + Chroma semantic recall  |
| 11 |  **PDF Knowledge Ingestion**                 | **PyPDFLoader** + **RecursiveCharacterTextSplitter**                         |
| 12 |  **Vector Embedding & Storage**              | **HuggingFaceEmbeddings** + **ChromaDB**, cached per-process and per-query   |
| 13 | **State-based Multi-Agent Orchestration**   | **LangGraph StateGraph** + **Conditional Edges** + async nodes for parallel fan-out |
| 14 | **Multi-source Knowledge Fusion**           | **LLM + RAG + Yahoo Finance + DuckDuckGo Combined Answer Synthesis**         |
| 15 | **Market Desk Agent**                       | Parallel (`asyncio.gather`) yfinance news + DuckDuckGo search, per-branch timeout and degradation |
| 16 | **Portfolio Analyst Agent**                 | Real allocation/volatility/drawdown/concentration via **pandas**/**NumPy** + real per-ticker price history; LLM only explains the numbers |
| 17 | **Due Diligence Agent**                     | One structured LLM critique (grounding, citation validity, unsupported figures, revision need) + deterministic pre-checks that can skip it entirely |
| 18 | **Compliance Officer Agent**                | Zero-LLM-call input sanitisation + output policy checks (guaranteed-returns language, unhedged directives, PII, unsourced figures, mandatory disclaimer) |
| 19 | **Model Gateway**                           | **LiteLLM**-routed Groq model tiers (answer/reasoning/classify) with rate-limit-aware fallback and short-lived response cache |
| 20 | **Human Review Queue**                      | SQLite-backed queue flagged by risk/compliance/degradation, `GET`/`POST /api/review` |
| 21 | **Query Audit Trail**                       | SQLModel/SQLite log of every query: source, agents run, latency, tokens, model, degradation |
| 22 | **Response & Retrieval Caching**            | `cachetools.TTLCache` layers per data type, with a correctness rule excluding live market data |
| 23 | **API Rate Limiting**                       | `slowapi`, keyed on `X-Forwarded-For`, configurable/disableable                |
| 24 | **API Development & Hosting**               | **FastAPI** (High-performance asynchronous endpoints)                        |
| 25 | **Modular Code Architecture**               | **Separation of Concerns** + **Service/Agent Modules**                       |
| 26 | **Responsive Premium UI**                   | **Vite + React** + **Tailwind CSS + DaisyUI**                                |
| 27 | **Cloud Deployment**                        | **Render** (Production hosting)                                              |
| 28 | **CI/CD Pipeline**                          | **GitHub Actions** (Automated Testing & Docker Deployment)                   |
| 29 | **Containerization for Portability**        | **Docker** (Multi-stage builds for Backend & Frontend)                        |

---

## **Evaluation**

One command, four tiers, every number from a real run — `cd backend && python -m evals.run_eval --tier all`. The offline tier runs on every pull request and **blocks the merge** if a metric falls below its floor. Four metrics come from **DeepEval**; the rest are deterministic, so they gate CI for free. Method, ablations and full caveats: [**reports/EVALUATION.md**](reports/EVALUATION.md) · raw numbers: [`evaluation_results.json`](reports/evaluation_results.json).

### Quality, before → after

| Metric | n | Before | After |
|---|---|---|---|
| Routing accuracy | 52 | 0.615 | **1.000** |
| — conceptual questions containing an acronym | 15 | 0.000 | **1.000** |
| Routing macro-F1 | 52 | 0.705 | **1.000** |
| Retrieval HitRate@3 | 26 | 0.308 | **0.577** |
| Retrieval MRR@3 | 26 | 0.218 | **0.417** |
| Retrieval Recall@3 (single-passage slice) | 19 | 0.250 | **0.465** |
| Task Success Rate (end-to-end) | 22 | — | **0.773** |
| — excluding provider outages | 20 | — | **0.850** |

The "before" router is frozen in `evals/baselines.py` and scored on the same cases in the same run, so the lift is re-derivable rather than remembered. The live tier was run twice; only latency moved.

### Safety and operations

| Metric | n | Value |
|---|---|---|
| Compliance exact-set violation match | 15 | **1.000** |
| Prompt-injection neutralisation | 5 | **1.000** |
| Benign-text preservation (over-redaction control) | 2 | **1.000** |
| Unsupported-figure rate | 22 | **0.045** |
| Latency p50 / p95 | 22 | **~1.0–1.2 s / ~4.3–4.8 s** |
| Cost per query | 22 | **~$0.00035** |
| DeepEval `NonAdviceMetric` (1.0 = no financial advice) | 10 | **0.700** — κ = **+0.412** vs human labels |
| DeepEval `ContextualRelevancyMetric` | 10 | **0.385** — separates retrieval hits from misses by **+0.326** |
| Judge vs human agreement, Answer Relevancy (κ) | 10 | **−0.176** — judge rejected, see above |

**The LLM judge failed its own validation, so its relevancy scores are not reported as quality metrics** (κ = −0.176, below chance; published with that verdict attached in [§4.6](reports/EVALUATION.md#46-judge-scored-quality--measured-and-not-trustworthy)). The same judge on a binary question — *does this answer tell the reader what to do with their money?* — reaches κ = +0.412 and caught a case the regex layer scored clean, which is why the rubric, not the model, is the suspect ([§4.7](reports/EVALUATION.md#47-framework-tier--deepeval-10-cases-each)).

### What it caught

| Defect | Effect |
|---|---|
| Two of three configured Groq models retired 2026-08-16 | The LLM half of the hallucination guard was silently inoperative |
| Any uppercase 2–5 letter word treated as a ticker | "What is an ETF?" triggered a ~15s live market fetch; all 15 acronym cases failed |
| `retry_count` never incremented, its only writer was never registered as a graph node | The RAG index was built, shipped and never queried |
| Committed vector index unreproducible from the code | Rebuilding alone moved HitRate@3 from 0.308 to 0.385 |
| `unhedged_directive` regex missed "contribute to the match, then open an IRA" | Caught by DeepEval's `NonAdviceMetric`, not the rule layer; left open rather than patched with one more pattern |

> **Caveats.** Samples are small (10–52 cases) and single-annotator — enough to separate 0.615 from 1.000, nowhere near enough to separate 0.577 from 0.60. Latency varies ~25% between runs, Faithfulness was never validated, and a defect in the harness itself is documented rather than quietly fixed. Full list: [report §6](reports/EVALUATION.md#6-caveats).

---

## **Project Structure**
```
TrueWealth-AI/
├── .github/
│   └── workflows/
│       ├── ci.yml              # Backend & Frontend Testing Workflow
│       └── main.yml            # Docker Build & Deployment Workflow
|
├── backend/
│   ├── app/
│   │   ├── agents/                       # Multi-agent Logic
│   │   │   ├── compliance_officer_agent.py # Guardrails: input sanitisation, output policy checks, disclaimer
│   │   │   ├── due_diligence_agent.py    # Grounding / citation / hallucination check + one bounded revision
│   │   │   ├── duckduckgo.py             # Web Search Agent (reached via Market Desk, not a graph node)
│   │   │   ├── executor.py               # Retry counter helper (vestigial, see reports/EVALUATION.md §5.3)
│   │   │   ├── generator.py              # Answer Synthesis Agent
│   │   │   ├── llm.py                    # Direct LLM Query Agent
│   │   │   ├── market_desk_agent.py      # Parallel yfinance news + DuckDuckGo coordinator
│   │   │   ├── memory.py                 # Short-term buffer + SQLite rehydration + semantic recall
│   │   │   ├── planner_agent.py          # Retry-counter reset helper (vestigial, see reports/EVALUATION.md §5.3)
│   │   │   ├── portfolio_analyst_agent.py # pandas/numpy portfolio + risk metrics, LLM only explains them
│   │   │   ├── rag.py                    # Document Retrieval Agent
│   │   │   └── yfinance.py               # Market News Agent (reached via Market Desk, not a graph node)
│   │   ├── core/                         # System Kernels
│   │   │   ├── cache.py                  # TTLCache layers (embeddings, RAG, news, DDG, answers)
│   │   │   ├── config.py                 # Constants, paths, and every env-overridable setting
│   │   │   ├── db.py                     # SQLModel/SQLite audit trail + review queue
│   │   │   ├── logger.py                 # Centralized Logging
│   │   │   ├── resilience.py             # Shared timeout+retry helper for outbound tool calls
│   │   │   ├── review.py                 # Human-review trigger rules
│   │   │   ├── state.py                  # Agentic State Definitions
│   │   │   └── workflow.py               # LangGraph StateGraph + routing logic
│   │   ├── tools/                        # Retrieval & Data Tools
│   │   │   ├── document_loader.py        # PDF Ingestion
│   │   │   ├── llm_client.py             # Groq LLM Client (still used directly by tests/tools)
│   │   │   ├── model_gateway.py          # LiteLLM Groq-tier routing + fallback + resilience cache
│   │   │   ├── search_tools.py           # Search Tool Definitions
│   │   │   └── vector_store.py           # ChromaDB Management (RAG + separate memory collection)
│   │   └── main.py                       # FastAPI Application Entry
│   ├── evals/                            # Offline evaluation harness (never imported by the app)
│   │   ├── datasets/
│   │   │   ├── golden_routing.json       # 52 labelled cases across 6 slices
│   │   │   ├── golden_retrieval.json     # 26 cases, gold resolved from verbatim book anchors
│   │   │   ├── golden_generation.json    # 22 end-to-end cases with reference answers
│   │   │   ├── golden_compliance.json    # 15 policy cases + 7 injection cases, incl. negative controls
│   │   │   ├── judge_validation.json     # Human labels used to check the LLM judge
│   │   │   ├── non_advice_labels.json    # Human labels used to check DeepEval's NonAdviceMetric
│   │   │   ├── thresholds.json           # CI gate floors, with the reasoning for each
│   │   │   └── pricing.json              # Groq per-1M token rates, sourced and dated
│   │   ├── metrics/                      # Pure metric functions, unit-tested
│   │   │   ├── routing.py                # Accuracy, per-class P/R/F1, confusion matrix, slices
│   │   │   ├── retrieval.py              # HitRate@k, Recall@k, MRR@k (nDCG kept as a diagnostic)
│   │   │   ├── generation.py             # Task success, unsupported-figure rate, judge aggregation
│   │   │   ├── compliance.py             # Exact-set match, per-rule false positives
│   │   │   ├── judge_agreement.py        # Cohen's kappa: lets the LLM judge fail
│   │   │   ├── registry.py               # Metric provenance: DeepEval / Ragas name vs ours
│   │   │   └── ops.py                    # Nearest-rank percentiles, token-accurate cost
│   │   ├── baselines.py                  # Frozen pre-fix router, so the lift stays re-derivable
│   │   ├── corpus.py                     # Anchor → gold chunk resolution against the live index
│   │   ├── framework.py                  # DeepEval NonAdvice + ContextualRelevancy, each validated
│   │   ├── instrumentation.py            # Wraps litellm to capture real per-call token usage
│   │   ├── judge.py                      # DeepEval judge on Groq, rate-paced, family-independent
│   │   └── run_eval.py                   # CLI: --tier offline | live | framework | all
│   ├── logs/                             # Persistent runtime & startup logs
│   ├── tests/                            # 100% statement/branch coverage test suite
│   │   ├── conftest.py                   # Mocking Infrastructure
│   │   ├── test_app.py                   # API Endpoint Tests
│   │   ├── test_cache.py
│   │   ├── test_compliance_officer_agent.py
│   │   ├── test_db.py
│   │   ├── test_document_loader.py
│   │   ├── test_duckduckgo_agent.py
│   │   ├── test_due_diligence_agent.py
│   │   ├── test_eval_regressions.py      # One test per defect the evaluation found
│   │   ├── test_evals_framework.py       # Framework tier: budget caps, provenance, validation
│   │   ├── test_evals_judge.py           # Judge JSON parsing, backoff and rate pacing
│   │   ├── test_evals_metrics.py         # Metric maths, incl. the alias/equivalence claims
│   │   ├── test_executor.py
│   │   ├── test_generator_agent.py
│   │   ├── test_llm_agent.py
│   │   ├── test_llm_client.py
│   │   ├── test_logger.py
│   │   ├── test_market_desk_agent.py
│   │   ├── test_memory.py
│   │   ├── test_model_gateway.py
│   │   ├── test_planner.py
│   │   ├── test_portfolio_analyst_agent.py
│   │   ├── test_rag.py
│   │   ├── test_rate_limit.py
│   │   ├── test_review.py
│   │   ├── test_state.py
│   │   ├── test_tool_getters.py
│   │   ├── test_vector_store.py
│   │   ├── test_workflow.py
│   │   └── test_yfinance_agent.py
│   ├── .env.example            # Every env variable, documented with defaults
│   ├── Dockerfile              # Python 3.12 Slim Environment
│   ├── requirements-eval.txt   # Evaluation-only dependencies, kept out of the runtime set
│   └── requirements.txt        # Pegged Backend Dependencies
|
├── reports/                    # Evaluation output, committed so the numbers are checkable
│   ├── EVALUATION.md           # Protocol, results, lift vs baseline, defects, caveats
│   ├── evaluation_results.json # Raw numbers from the current run
│   ├── baseline_offline.json   # Pre-fix baseline, kept for comparison
│   ├── live_run_a.json         # A second live run, kept to show run-to-run variance
│   └── generation_records.json # Per-case live output, so a judge pass can be resumed
|
├── frontend/
│   ├── src/
│   │   ├── api/                # Axios Client for FastAPI
│   │   │   └── client.js
│   │   ├── components/         # Glassmorphic UI Components
│   │   │   ├── ChatInterface.jsx
│   │   │   ├── Sidebar.jsx
│   │   │   ├── StatusBar.jsx
│   │   │   └── WelcomeCard.jsx
│   │   ├── test/               # Vitest Setup
│   │   │   └── setup.js
│   │   ├── App.jsx             # Main Routing & Layout
│   │   ├── index.css           # Tailwind & Glassmorphic Styles
│   │   └── main.jsx             # React Entry Point
│   ├── public/                 # Static Assets
│   ├── Dockerfile              # Node.js 20 Build Environment
│   ├── package.json            # Frontend Dependencies & ESLint
│   ├── tailwind.config.js      # DaisyUI & Theme Config
│   └── vite.config.js          # Vite & Proxy Configuration
|
├── app.png                     # Demo picture
├── app-1.png                   # Demo picture
├── demo.mp4                    # Demo video
├── docker-compose.yml          # Unified Container Orchestration
├── LICENSE                     # MIT License
├── README.md                   # Project Documentation
├── render.yaml                 # Render Deployment Config
├── run.py                      # Unified Local Startup Script
└── setup.py                    # Backend Package Metadata
```

---

## **System Architecture**

```mermaid
flowchart TD
    A[User Query] --> B[Recall Memory<br/>buffer + SQLite rehydrate + semantic recall]
    B --> R{Route Intent<br/>regex, zero LLM calls}

    R -->|portfolio keywords| PA[Portfolio Analyst Agent<br/>pandas/numpy metrics + 1 LLM call]
    R -->|market/ticker keywords| MD[Market Desk Agent<br/>yfinance + DuckDuckGo in parallel]
    R -->|general question| LLM[Query LLM<br/>answer-tier via Model Gateway]

    LLM -->|"answered confidently"| DD
    LLM -->|"said I don't know"| RAGF[RAG: PDF Retrieval]
    RAGF --> GEN[Generator Agent]
    MD --> GEN
    GEN --> DD[Due Diligence Agent<br/>grounding / citations / unsupported figures]
    PA --> DD

    DD -->|needs_revision| REV[One bounded revision<br/>answer-tier LLM call]
    REV --> COMP
    DD --> COMP[Compliance Officer Agent<br/>0 LLM calls: sanitise, policy checks, disclaimer]

    COMP --> FLAG{Needs human review?<br/>risk / violation / unsupported figure / market data gap}
    FLAG -->|yes| QUEUE[(Review Queue<br/>SQLite)]
    FLAG --> STORE[Store Memory<br/>buffer + Chroma semantic embed]
    STORE --> RESP[Advisor Response]

    MG[[Model Gateway<br/>LiteLLM: answer/reasoning/classify tiers<br/>fallback + cache on exhaustion]] -.serves.-> LLM
    MG -.serves.-> GEN
    MG -.serves.-> DD
    MG -.serves.-> PA

    AUDIT[(Query Audit Trail<br/>SQLite)] -.logs every turn.-> RESP
    HUMAN[Advisor] -->|GET/POST /api/review| QUEUE

    subgraph EVAL ["Evaluation harness, backend/evals, never imported by the app"]
        direction TB
        GOLD[(Golden sets<br/>routing 52 · retrieval 26<br/>generation 22 · compliance 15+7)]
        T1["Tier 1 · offline, no network<br/>routing · retrieval · compliance<br/>deterministic, safe as a CI gate"]
        T2["Tier 2 · live<br/>task success · latency · cost<br/>paced to dodge free-tier throttling"]
        T3["Tier 3 · judged<br/>DeepEval faithfulness · answer relevancy<br/>qwen3.8-27b, a different family"]
        T4["Tier 4 · framework<br/>DeepEval non-advice · contextual relevancy<br/>10 cases each, hard-capped"]
        VAL{{"Validation gate<br/>human labels · Cohen's κ<br/>gold-set separation"}}
        GOLD --> T1
        GOLD --> T2
        T2 --> T3
        T2 --> T4
        T1 --> T4
        T3 --> VAL
        T4 --> VAL
        T1 --> REPORT[/reports/EVALUATION.md<br/>+ evaluation_results.json/]
        VAL -->|"score + verdict, never score alone"| REPORT
    end

    R -.sampled by.-> T1
    RAGF -.sampled by.-> T1
    COMP -.sampled by.-> T1
    RESP -.sampled by.-> T2
    BASE[[baselines.py<br/>frozen pre-fix router]] -.scored alongside.-> T1
```

---

## **Performance Metrics**

Measured by the evaluation harness with a real Groq API key against the live workflow — **not** a simulated or mocked benchmark. Sample size is small (22 queries, two runs) and reported as such rather than dressed up as a large-scale study. Where two runs of identical code disagreed, both are shown. Full method and caveats: [reports/EVALUATION.md](reports/EVALUATION.md#44-live--22-cases-two-runs).

| Metric                          | Run A / Run B | Notes |
|----------------------------------|------------|-------|
| Mean latency (22 queries)         | 1.48s / 1.71s | First query of the process discarded as warm-up: it pays a one-time embedding-model load no later user pays |
| P50 latency                       | 0.96s / 1.19s | Nearest-rank, so each figure is a latency that actually occurred |
| P95 latency                       | 4.78s / 4.30s | Driven by the market-desk path, not the LLM calls |
| Max                               | 5.88s / 6.45s | |
| Cost per query                    | $0.000373 / $0.000350 | Real input/output token counts priced at Groq's published per-1M rates; no cached-input discount claimed |
| Backend test coverage             | 100% statements, 100% branches | 242 tests, `pytest --cov=app --cov-branch`, no real network/LLM calls |
| Frontend test coverage            | 77.23% statements/lines, 80.55% branch, 47.36% functions | 5 tests, `vitest --coverage`; not chased to 100% this session |

**Caching, isolated from network variance** (mocked calls, so this measures the mechanism, not the internet):
- Answer cache hit vs. a real Groq call: **2.96s → 0.0119s (~250x)**
- RAG retrieval cache hit vs. cold retrieval (embedding load + similarity search): **7.4s → 0.00002s**
- Market-desk parallel fan-out vs. sequential (2 mocked 2s branches): **4.01s → 2.01s (2.00x)**, matching theory for two equal-latency branches

---

## **API Endpoints**

| Endpoint | Method | Rate limit | Cache behavior | Notes |
|---|---|---|---|---|
| `/api/chat` | POST | 20/min (configurable, `X-Forwarded-For`-aware) | Answer cached unless the source drew on live market data (`yfinance`, `market_desk`, `portfolio_analysis`) | Accepts an optional `portfolio: [{ticker, shares}]` field; response gains `degraded`, `compliance`, `verification`, `portfolio_analysis` fields (all additive, existing fields unchanged) |
| `/api/health` | GET | none | none | Unchanged |
| `/api/history` | GET | none | none | Paginated (`limit`, `offset`) query audit log |
| `/api/stats` | GET | none | none | Aggregates: latency, degradation/fallback/compliance/high-risk counts, source and model breakdowns, review queue counts, human agreement rate |
| `/api/review` | GET | none | none | Paginated human review queue (`limit`, `offset`, `status`); **unauthenticated** |
| `/api/review/{id}` | POST | 20/min | n/a | Records a human verdict (`approved`/`rejected`/`needs_correction`) alongside the model's original answer, never overwriting it; **unauthenticated** |

---

## **Technical Infrastructure**

### **1. Testing & Reliability**
The project runs 135 backend tests at 100% statement and branch coverage, and 5 frontend tests, none of which touch the real network, a real LLM, or load real model weights.

#### **Backend Tests (Pytest)**

- **Run all tests**:
  ```bash
  cd backend
  pytest
  ```
- **Run with coverage**:
  ```bash
  pytest --cov=app --cov-branch --cov-report=term-missing tests/
  ```

#### **Frontend Tests (Vitest)**
Component-level and integration tests using Vitest and React Testing Library.
- **Run tests**:
  ```bash
  cd frontend
  npm test
  ```
- **Run with coverage**:
  ```bash
  npx vitest run --coverage
  ```
- **Run linter**:
  ```bash
  npm run lint
  ```

### **2. Docker & Deployment**
TrueWealth AI is fully containerized for consistent deployment across environments.

#### **Docker Usage**
- **Unified Launch**: Build and start both backend and frontend services using Docker Compose.
  ```bash
  docker-compose up --build
  ```
- **Persistent Logs**: Application logs are automatically mapped to the host's `backend/logs/` directory for persistence across container restarts.

#### **Multi-Stage Builds**
- **Backend Dockerfile**: Optimized Python 3.12 slim image.
- **Frontend Dockerfile**: Multi-stage build that compiles React via Node.js and serves the production build.

### **3. CI/CD Lifecycle**
GitHub Actions handles the full lifecycle:
1. **CI**: Linting and tests are run on every pull request.
2. **Evaluation gate**: the offline evaluation tier runs on every pull request and **fails the build** if routing accuracy, retrieval HitRate@3/MRR@3 or any compliance metric drops below its floor in [`backend/evals/datasets/thresholds.json`](backend/evals/datasets/thresholds.json). It needs no API key and makes no network call, so a red build means the code changed, not that a provider was busy. The live tier is deliberately *not* gated.
3. **CD**: On successful merge to `main`, Docker images are rebuilt and deployed to **Render**.

---

## **Getting Started**

### **Prerequisites**
- Python 3.12+
- Node.js 20+
- Groq API Key

### **Local Setup**
1. **Clone & Explore**:
   ```bash
   git clone https://github.com/Md-Emon-Hasan/TrueWealth-AI.git
   cd TrueWealth-AI
   ```
2. **Environment**:
   Copy `backend/.env.example` to `backend/.env` and set your `GROQ_API_KEY`. Everything else in that file is optional and defaults sensibly.
3. **Launch**:
   ```bash
   python run.py
   ```
   - UI: `http://localhost:3000`
   - API Docs: `http://localhost:5001/docs`

---

## **Limitations**

- **The model gateway's fallback chain covers Groq model throttling, not provider outage.**
- **Every due-diligence and compliance threshold is an unvalidated starting point**
- **`yfinance` (both the news tool and the price-history fetch used by Portfolio Analyst) is an unofficial Yahoo Finance scraper with no SLA and no official support.**
- **DuckDuckGo search depends on the `ddgs` package**

---

## **Developer**

**Md Emon Hasan** — Machine Learning Engineer

[![Portfolio](https://img.shields.io/badge/Portfolio-emonlabs--ai-4C1D95?logo=googlechrome&logoColor=white)](https://emonlabs-ai.hitechparks.com/)
[![Email](https://img.shields.io/badge/Email-emon.mlengineer%40gmail.com-EA4335?logo=gmail&logoColor=white)](mailto:emon.mlengineer@gmail.com)
[![WhatsApp](https://img.shields.io/badge/WhatsApp-%2B8801834363533-25D366?logo=whatsapp&logoColor=white)](https://wa.me/8801834363533)
[![GitHub](https://img.shields.io/badge/GitHub-Md--Emon--Hasan-181717?logo=github&logoColor=white)](https://github.com/Md-Emon-Hasan)
[![LinkedIn](https://img.shields.io/badge/LinkedIn-Md%20Emon%20Hasan-0A66C2?logo=linkedin&logoColor=white)](https://www.linkedin.com/in/md-emon-hasan-695483237/)
[![Hugging Face](https://img.shields.io/badge/Hugging%20Face-emonHasan01-FFD21E?logo=huggingface&logoColor=black)](https://huggingface.co/emonHasan01)
[![Medium](https://img.shields.io/badge/Medium-%40emon.mlengineer-000000?logo=medium&logoColor=white)](https://medium.com/@emon.mlengineer)
