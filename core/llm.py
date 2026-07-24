import getpass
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

logger = get_logger(__name__)

if "DEEPSEEK_API_KEY" not in os.environ:
    os.environ["DEEPSEEK_API_KEY"] = getpass.getpass("Enter your DeepSeek API key: ")


# ── Standard plan LLM ────────────────────────────────────────────────────────
# Uses the free-tier output token ceiling (MAX_FREE_OUTPUT_TOKEN).
deepseek_llm = ChatDeepSeek(
    model="deepseek-v4-flash",
    temperature=0,
    max_tokens=MAX_FREE_OUTPUT_TOKEN,
    timeout=None,
    max_retries=2,
    api_key=DEEPSEEK_API_KEY,
)

deepseek_llm_for_rectrival = ChatDeepSeek(
    model="deepseek-v4-flash",
    temperature=0,
    timeout=None,
    max_retries=2,
    api_key=DEEPSEEK_API_KEY,
)

# ── Pro plan LLM (standard model, higher limits) ─────────────────────────────
# Uses the pro-tier output token ceiling (MAX_PRO_OUTPUT_TOKEN).
deepseek_pro_llm = ChatDeepSeek(
    model="deepseek-v4-pro",
    temperature=0,
    max_tokens=MAX_PRO_OUTPUT_TOKEN,
    timeout=None,
    max_retries=2,
    api_key=DEEPSEEK_API_KEY,
)

# ── Pro plan — Reasoning LLM (pro-only) ──────────────────────────────────────
# Uses the dedicated reasoning output token ceiling (MAX_REASONING_OUTPUT_TOKEN).
deepseek_reasonor = ChatDeepSeek(
    model="deepseek-v4-pro",
    temperature=0,
    max_tokens=MAX_REASONING_OUTPUT_TOKEN,
    timeout=None,
    max_retries=2,
    api_key=DEEPSEEK_API_KEY,
)

logger.info(
    "LLM instances initialised — std max_tokens=%d, pro max_tokens=%d, reasoner max_tokens=%d",
    MAX_FREE_OUTPUT_TOKEN,
    MAX_PRO_OUTPUT_TOKEN,
    MAX_REASONING_OUTPUT_TOKEN,
)
