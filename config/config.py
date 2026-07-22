import os
import sys
from dotenv import load_dotenv

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


load_dotenv()

# Qdrant Configuration
CLUSTERENDPOINT = os.getenv("CLUSTERENDPOINT")
QDRANT_URL = os.getenv("QDRANT_URL")
QDRANT_API_KEY = os.getenv("QDRANT_API_KEY")

CONSTITUTION_COLLECTION_NAME = os.getenv("CONSTITUTION_COLLECTION_NAME", "sri_lanka_constitution_v1")
MUSLIM_COLLECTION_NAME = os.getenv("MUSLIM_COLLECTION_NAME", "sri_lanka_muslim_law_v1")
THESAWALAME_COLLECTION_NAME = os.getenv("THESAWALAME_COLLECTION_NAME", "sri_lanka_thesawalame_law_v1")
KANDY_COLLECTION_NAME = os.getenv("KANDY_COLLECTION_NAME", "sri_lanka_kandy_law_v1")
CRIMINAL_COLLECTION_NAME = os.getenv("CRIMINAL_COLLECTION_NAME", "sri_lanka_criminal_law_v1")
CIVIL_COLLECTION_NAME = os.getenv("CIVIL_COLLECTION_NAME", "sri_lanka_civil_law_v1")
ROMAN_COLLECTION_NAME = os.getenv("ROMAN_COLLECTION_NAME", "sri_lanka_roman_law_v1")
PENAL_CODE_COLLECTION_NAME = os.getenv("PENAL_CODE_COLLECTION_NAME", "sri_lanka_pannal_code_v1")
EVIDENCE_COLLECTION_NAME = os.getenv("EVIDANCE_COLLECTION", "sri_lanka_evidence_law_v1")
# Vector size must match the Qdrant Inference model dimensionality:
# - sentence-transformers/all-minilm-l6-v2  → 384 (FREE, server-side)
# - intfloat/multilingual-e5-small          → 384 (FREE, server-side)
# - models/gemini-embedding-001             → 768 or 3072 (Google API, rate-limited)
VECTOR_SIZE = int(os.getenv("VECTOR_SIZE", 384))

# Embedding Configuration (DEPRECATED — embeddings are now handled server-side by Qdrant Inference)
# Kept for backwards compatibility only; not used by vectoring.py anymore.
EMBEDDING_MODEL_NAME = os.getenv("EMBEDDING_MODEL_NAME", "sentence-transformers/all-minilm-l6-v2")
DEVICE = os.getenv("DEVICE")

# Text Splitting Configuration
CHUNK_SIZE = int(os.getenv("CHUNK_SIZE", 1000))
CHUNK_OVERLAP = int(os.getenv("CHUNK_OVERLAP", 100))

# Data Configuration
CONSTITUTION_PDF_PATH = os.getenv("CONSTITUTION_PDF_PATH")
if (
    CONSTITUTION_PDF_PATH
    and not os.path.exists(CONSTITUTION_PDF_PATH)
    and os.path.exists(os.path.join("data", CONSTITUTION_PDF_PATH))
):
    CONSTITUTION_PDF_PATH = os.path.join("data", CONSTITUTION_PDF_PATH)


MUSLIM_LAW_PDF_PATH = os.getenv("MUSLIM_LAW_PDF_PATH")
if (
    MUSLIM_LAW_PDF_PATH
    and not os.path.exists(MUSLIM_LAW_PDF_PATH)
    and os.path.exists(os.path.join("data", MUSLIM_LAW_PDF_PATH))
):
    MUSLIM_LAW_PDF_PATH = os.path.join("data", MUSLIM_LAW_PDF_PATH)

THESAWALAMAI_LAW_PDF_PATH = os.getenv("THESAWALAMAI_LAW_PDF_PATH")
if (
    THESAWALAMAI_LAW_PDF_PATH
    and not os.path.exists(THESAWALAMAI_LAW_PDF_PATH)
    and os.path.exists(os.path.join("data", THESAWALAMAI_LAW_PDF_PATH))
):
    THESAWALAMAI_LAW_PDF_PATH = os.path.join("data", THESAWALAMAI_LAW_PDF_PATH)

CRIMINAL_LAW_PDF_PATH = os.getenv("CRIMINAL_LAW_PDF_PATH")
if (
    CRIMINAL_LAW_PDF_PATH
    and not os.path.exists(CRIMINAL_LAW_PDF_PATH)
    and os.path.exists(os.path.join("data", CRIMINAL_LAW_PDF_PATH))
):
    CRIMINAL_LAW_PDF_PATH = os.path.join("data", CRIMINAL_LAW_PDF_PATH)

CIVIL_LAW_PDF_PATH = os.getenv("CIVIL_LAW_PDF_PATH")
if (
    CIVIL_LAW_PDF_PATH
    and not os.path.exists(CIVIL_LAW_PDF_PATH)
    and os.path.exists(os.path.join("data", CIVIL_LAW_PDF_PATH))
):
    CIVIL_LAW_PDF_PATH = os.path.join("data", CIVIL_LAW_PDF_PATH)

KANDY_LAW_PDF_PATH = os.getenv("KANDYAN_LAW_PDF_PATH")
if (
    KANDY_LAW_PDF_PATH
    and not os.path.exists(KANDY_LAW_PDF_PATH)
    and os.path.exists(os.path.join("data", KANDY_LAW_PDF_PATH))
):
    KANDY_LAW_PDF_PATH = os.path.join("data", KANDY_LAW_PDF_PATH)

ROMAN_LAW_PDF_PATH = os.getenv("ROMAN_LAW_PDF_PATH")
if (
    ROMAN_LAW_PDF_PATH
    and not os.path.exists(ROMAN_LAW_PDF_PATH)
    and os.path.exists(os.path.join("data", ROMAN_LAW_PDF_PATH))
):
    ROMAN_LAW_PDF_PATH = os.path.join("data", ROMAN_LAW_PDF_PATH)

PENAL_CODE_PDF_PATH = os.getenv("PENAL_CODE_PDF_PATH")
if (
    PENAL_CODE_PDF_PATH
    and not os.path.exists(PENAL_CODE_PDF_PATH)
    and os.path.exists(os.path.join("data", PENAL_CODE_PDF_PATH))
):
    PENAL_CODE_PDF_PATH = os.path.join("data", PENAL_CODE_PDF_PATH)

EVIDENCE_PDF_PATH = os.getenv("EVIDANCE_PDF_PATH")
if (
    EVIDENCE_PDF_PATH
    and not os.path.exists(EVIDENCE_PDF_PATH)
    and os.path.exists(os.path.join("data", EVIDENCE_PDF_PATH))
):
    EVIDENCE_PDF_PATH = os.path.join("data", EVIDENCE_PDF_PATH)

MODEL_NAME = os.getenv("MODEL_NAME")

GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY")
DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY")

# Agent JWT secret — shared with the Next.js frontend via AGENT_JWT_SECRET env var
AGENT_JWT_SECRET = os.getenv("AGENT_JWT_SECRET", "")

# ── Plan-tier token limits ────────────────────────────────────────────────────
# IMPORTANT — TARGET vs HARD CAP:
# "_TARGET_OUTPUT_TOKEN" is the length we tell the MODEL to aim for inside the
# prompt (this is what actually controls your average per-request cost).
# "_OUTPUT_TOKEN" (no _TARGET) is the hard ceiling passed to the API as
# `max_tokens` — the point where DeepSeek physically stops generating.
#
# These two numbers must NOT be equal. An LLM writing structured markdown
# (headers, an executive summary, a section per sub-question, citations, a
# fixed closing disclaimer) cannot hit an exact token count on the way there —
# it will overshoot the stated target most of the time. If the hard cap equals
# the target, every overshoot becomes a mid-sentence truncation. Keeping the
# hard cap ~30-40% above the target gives the model room to actually finish
# (including the mandatory disclaimer) while the prompt-level target still
# keeps the *typical* response — and therefore the typical cost — near budget.

# Standard (free) plan
MAX_FREE_INPUT_TOKEN = int(os.getenv("MAX_FREE_INPUT_TOKEN", 300))
MAX_FREE_TARGET_OUTPUT_TOKEN = int(os.getenv("MAX_FREE_TARGET_OUTPUT_TOKEN", 650))   # told to the model
MAX_FREE_OUTPUT_TOKEN = int(os.getenv("MAX_FREE_OUTPUT_TOKEN", 900))                  # hard API cap

# Pro plan
MAX_PRO_INPUT_TOKEN = int(os.getenv("MAX_PRO_INPUT_TOKEN", 1200))
MAX_PRO_TARGET_OUTPUT_TOKEN = int(os.getenv("MAX_PRO_TARGET_OUTPUT_TOKEN", 1800))
MAX_PRO_OUTPUT_TOKEN = int(os.getenv("MAX_PRO_OUTPUT_TOKEN", 2300))

# Reasoning workflow (pro-only)
# Note: for deepseek-reasoner, `max_tokens` bounds only the FINAL answer
# (after its internal chain-of-thought), so it needs the same headroom logic.
MAX_REASONING_DEPTH = int(os.getenv("MAX_REASONING_DEPTH", 3))
MAX_REASONING_INPUT_TOKEN = int(os.getenv("MAX_REASONING_INPUT_TOKEN", 1200))
MAX_REASONING_TARGET_OUTPUT_TOKEN = int(os.getenv("MAX_REASONING_TARGET_OUTPUT_TOKEN", 1500))
MAX_REASONING_OUTPUT_TOKEN = int(os.getenv("MAX_REASONING_OUTPUT_TOKEN", 1950))

# ── Plan-tier feature flags ───────────────────────────────────────────────────
# Standard plan: reasoning workflow is NOT available
STD_ALLOW_REASONING = False
# Pro plan: reasoning workflow IS available
PRO_ALLOW_REASONING = True


# ── Startup validation ────────────────────────────────────────────────────────

def validate_config() -> None:
    """Validate that all required environment variables are set.

    Called once at import time so the server fails fast at startup with a clear
    error message rather than raising a cryptic ``AttributeError`` or
    ``ConnectionRefusedError`` later during a live request.

    Raises:
        EnvironmentError: If one or more required variables are missing.
    """
    required: dict[str, str | None] = {
        "QDRANT_URL": QDRANT_URL,
        "DEEPSEEK_API_KEY": DEEPSEEK_API_KEY,
        "GOOGLE_API_KEY": GOOGLE_API_KEY,
        "AGENT_JWT_SECRET": AGENT_JWT_SECRET if AGENT_JWT_SECRET else None,
    }

    missing = [name for name, value in required.items() if not value]

    if missing:
        raise EnvironmentError(
            f"Missing required environment variable(s): {', '.join(missing)}. "
            "Please set them in your .env file or container environment before starting the server."
        )


# Run validation immediately on import so any missing config is reported before
# the application tries to connect to any external service.
validate_config()