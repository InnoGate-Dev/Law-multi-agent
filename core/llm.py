import os
import sys

# Add the project root to sys.path to allow importing sibling modules like 'config'
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from langchain_deepseek import ChatDeepSeek
from config import (
    DEEPSEEK_API_KEY,
    MODEL_NAME,
    MAX_FREE_OUTPUT_TOKEN,
    MAX_PRO_OUTPUT_TOKEN,
    MAX_REASONING_OUTPUT_TOKEN,
)
from core.logger import get_logger
from core.exceptions import AgentInitialisationError

logger = get_logger(__name__)

# Validate API key presence (config.validate_config() already ran at import;
# this is an extra guard at the LLM layer).
if not DEEPSEEK_API_KEY:
    raise EnvironmentError(
        "DEEPSEEK_API_KEY is not set. "
        "Please add it to your .env file before starting the server."
    )


def _build_llm(model: str, max_tokens: int, label: str) -> ChatDeepSeek:
    """Instantiate a ChatDeepSeek instance, raising AgentInitialisationError on failure."""
    try:
        instance = ChatDeepSeek(
            model=model,
            temperature=0,
            max_tokens=max_tokens,
            timeout=None,
            max_retries=2,
            api_key=DEEPSEEK_API_KEY,
        )
        logger.debug("LLM '%s' (%s, max_tokens=%d) initialised successfully.", label, model, max_tokens)
        return instance
    except Exception as exc:
        logger.error(
            "Failed to initialise LLM '%s' (model=%s): %s",
            label, model, exc, exc_info=True
        )
        raise AgentInitialisationError(
            f"Could not initialise '{label}' LLM (model={model}): {exc}"
        ) from exc


# ── Standard plan LLM ────────────────────────────────────────────────────────
# Uses the free-tier output token ceiling (MAX_FREE_OUTPUT_TOKEN).
deepseek_llm = _build_llm(
    model="deepseek-chat",
    max_tokens=MAX_FREE_OUTPUT_TOKEN,
    label="std",
)

# Retrieval LLM — no max_tokens cap so tool outputs aren't truncated
try:
    deepseek_llm_for_rectrival = ChatDeepSeek(
        model="deepseek-chat",
        temperature=0,
        timeout=None,
        max_retries=2,
        api_key=DEEPSEEK_API_KEY,
    )
    logger.debug("LLM 'retrieval' (deepseek-chat, uncapped) initialised successfully.")
except Exception as exc:
    logger.error("Failed to initialise retrieval LLM: %s", exc, exc_info=True)
    raise AgentInitialisationError(f"Could not initialise retrieval LLM: {exc}") from exc

# ── Pro plan LLM (standard model, higher limits) ─────────────────────────────
# Uses the pro-tier output token ceiling (MAX_PRO_OUTPUT_TOKEN).
deepseek_pro_llm = _build_llm(
    model="deepseek-chat",
    max_tokens=MAX_PRO_OUTPUT_TOKEN,
    label="pro",
)

# ── Pro plan — Reasoning LLM (pro-only) ──────────────────────────────────────
# Uses the dedicated reasoning output token ceiling (MAX_REASONING_OUTPUT_TOKEN).
deepseek_reasonor = _build_llm(
    model="deepseek-reasoner",
    max_tokens=MAX_REASONING_OUTPUT_TOKEN,
    label="pro-reasoner",
)

logger.info(
    "LLM instances initialised — std max_tokens=%d, pro max_tokens=%d, reasoner max_tokens=%d",
    MAX_FREE_OUTPUT_TOKEN,
    MAX_PRO_OUTPUT_TOKEN,
    MAX_REASONING_OUTPUT_TOKEN,
)
