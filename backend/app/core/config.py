import os

# Model Configurations
# Measured on the 26-case retrieval golden set, same chunking, same k: all-MiniLM-L6-v2
# scored HitRate@3 0.385, BAAI/bge-small-en-v1.5 scored 0.577. Same 384 dimensions and
# the same size class, so the gain costs nothing at query time. See reports/EVALUATION.md.
EMBEDDINGS_MODEL = os.getenv("EMBEDDINGS_MODEL", "BAAI/bge-small-en-v1.5")
MEMORY_LIMIT = 10

# File Paths
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_DIR = os.path.join(BASE_DIR, "finance_db")
PDF_PATH = os.path.join(BASE_DIR, "data", "The Intelligent Investor - BENJAMIN GRAHAM.pdf")

# RAG Configurations
# 1000/100 beat both 400/80 and 250/50 on the golden set, so the chunk size is measured,
# not inherited: smaller chunks lost the surrounding context the embedding needs.
CHUNK_SIZE = 1000
CHUNK_OVERLAP = 100
RETRIEVER_TOP_K = int(os.getenv("RETRIEVER_TOP_K", 3))
# Ingestion filters. A chunk shorter than this is a page-break fragment; one with a
# higher digit ratio is an index page or a price table, not prose that answers anything.
MIN_CHUNK_CHARS = int(os.getenv("MIN_CHUNK_CHARS", 200))
MAX_CHUNK_DIGIT_RATIO = float(os.getenv("MAX_CHUNK_DIGIT_RATIO", 0.25))

# Persistence
SQLITE_PATH = os.getenv("SQLITE_PATH", os.path.join(BASE_DIR, "truewealth.sqlite3"))

# Cache TTLs, seconds
EMBEDDING_CACHE_TTL = int(os.getenv("EMBEDDING_CACHE_TTL", 60 * 60 * 24 * 7))
RAG_CACHE_TTL = int(os.getenv("RAG_CACHE_TTL", 60 * 30))
MARKET_QUOTE_CACHE_TTL = int(os.getenv("MARKET_QUOTE_CACHE_TTL", 45))
NEWS_CACHE_TTL = int(os.getenv("NEWS_CACHE_TTL", 600))
DDG_CACHE_TTL = int(os.getenv("DDG_CACHE_TTL", 1200))
# never longer than market-data TTL, an answer built on a live quote can't outlive the quote
ANSWER_CACHE_TTL = min(MARKET_QUOTE_CACHE_TTL, int(os.getenv("ANSWER_CACHE_TTL", 120)))
CACHE_MAXSIZE = int(os.getenv("CACHE_MAXSIZE", 256))

# Rate limiting
RATE_LIMIT_ENABLED = os.getenv("RATE_LIMIT_ENABLED", "true").lower() == "true"
RATE_LIMIT = os.getenv("RATE_LIMIT", "20/minute")

# Outbound tool network behavior
TOOL_TIMEOUT_SECONDS = float(os.getenv("TOOL_TIMEOUT_SECONDS", 8))
TOOL_RETRY_LIMIT = int(os.getenv("TOOL_RETRY_LIMIT", 1))
# yfinance news fetches and renders full article pages via WebBaseLoader, measured ~13s in practice
MARKET_DESK_TIMEOUT_SECONDS = float(os.getenv("MARKET_DESK_TIMEOUT_SECONDS", 15))

# Model gateway, all Groq-hosted, tiered by task cost/quality tradeoff.
# Groq retired llama-3.3-70b-versatile and llama-3.1-8b-instant on 2026-08-16, both returned
# model_not_found, which took the whole "reasoning" chain down and silently disabled the
# due-diligence LLM critique. Replacements below were probed against the live API, not assumed.
# Only Groq "Production" models are used here. qwen/qwen3.8-27b also works and is a
# different model family, but Groq lists it as Preview ("may be discontinued at short
# notice"), which is exactly how the retirement above broke this config. It is used as
# the offline eval judge instead, where a discontinuation costs a rerun, not an outage.
MODEL_ANSWER = os.getenv("MODEL_ANSWER", "openai/gpt-oss-120b")
MODEL_REASONING = os.getenv("MODEL_REASONING", "openai/gpt-oss-120b")
MODEL_CLASSIFY = os.getenv("MODEL_CLASSIFY", "openai/gpt-oss-20b")
GATEWAY_CACHE_TTL = int(os.getenv("GATEWAY_CACHE_TTL", 300))
GATEWAY_RETRY_LIMIT = int(os.getenv("GATEWAY_RETRY_LIMIT", 1))

# due diligence, thresholds below are unvalidated starting points
DUE_DILIGENCE_SKIP_WHEN_CLEAN = os.getenv("DUE_DILIGENCE_SKIP_WHEN_CLEAN", "true").lower() == "true"
DUE_DILIGENCE_MAX_REVISIONS = int(os.getenv("DUE_DILIGENCE_MAX_REVISIONS", 1))

# portfolio analysis
PORTFOLIO_HISTORY_PERIOD = os.getenv("PORTFOLIO_HISTORY_PERIOD", "6mo")
PORTFOLIO_CONCENTRATION_THRESHOLD_PCT = float(os.getenv("PORTFOLIO_CONCENTRATION_THRESHOLD_PCT", 40))

# semantic memory, on top of the MEMORY_LIMIT recency buffer above
SEMANTIC_MEMORY_TOP_K = int(os.getenv("SEMANTIC_MEMORY_TOP_K", 3))
MEMORY_COLLECTION_NAME = "conversation_memory"

# human review queue triggers, unvalidated starting points
REVIEW_ON_HIGH_RISK = os.getenv("REVIEW_ON_HIGH_RISK", "true").lower() == "true"
REVIEW_ON_COMPLIANCE_VIOLATION = os.getenv("REVIEW_ON_COMPLIANCE_VIOLATION", "true").lower() == "true"
REVIEW_ON_UNSUPPORTED_FIGURES = os.getenv("REVIEW_ON_UNSUPPORTED_FIGURES", "true").lower() == "true"
REVIEW_ON_MARKET_DATA_UNAVAILABLE = os.getenv("REVIEW_ON_MARKET_DATA_UNAVAILABLE", "true").lower() == "true"
# violations that auto-fix themselves (the disclaimer gets appended regardless) don't need a human
REVIEW_IGNORED_VIOLATIONS = {"missing_disclaimer"}
