"""
Centralized LangSmith tracing setup for the law-agent ai-agent application.

This module:
  1. Validates that all required LANGSMITH_* environment variables are present.
  2. Initialises a shared langsmith.Client instance that all modules can import.
  3. Exposes a `trace_metadata()` helper for injecting rich per-request metadata
     (user_id, session_id, subscription plan, agent_label, etc.) into @traceable
     runs via the `metadata` kwarg or langsmith_extra context.

Usage
-----
Import wherever you need the shared client or metadata helper:

    from core.tracing import ls_client, trace_metadata

In a @traceable function, pass extra context like:
    @traceable(name="planner_node", tags=["planner", "std"])
    def planner_node(state, ...):
        ...

For per-request metadata injection call trace_metadata() and pass the result
as the `langsmith_extra` kwarg when calling a traceable function, or use
`with langsmith.trace(...)` as a context manager.
"""

import os
import sys

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from typing import Optional
import langsmith
from langsmith import Client

from core.logger import get_logger

logger = get_logger(__name__)


# ── Validate environment ──────────────────────────────────────────────────────
_REQUIRED_VARS = [
    "LANGSMITH_API_KEY",
    "LANGSMITH_PROJECT",
    "LANGSMITH_ENDPOINT",
]

_missing = [v for v in _REQUIRED_VARS if not os.getenv(v)]
if _missing:
    logger.warning(
        "LangSmith tracing is DISABLED — missing env var(s): %s. "
        "Set LANGSMITH_TRACING=true and provide all required keys to enable.",
        ", ".join(_missing),
    )
else:
    # Ensure the SDK picks up the project name correctly.
    # The env var must be set BEFORE the Client is constructed.
    os.environ.setdefault("LANGSMITH_PROJECT", os.getenv("LANGSMITH_PROJECT", "NithiAI"))

_tracing_enabled: bool = (
    os.getenv("LANGSMITH_TRACING", "false").lower() == "true"
    and not _missing
)

# ── Shared LangSmith client ───────────────────────────────────────────────────
ls_client: Optional[Client] = None
if _tracing_enabled:
    try:
        ls_client = Client(
            api_url=os.getenv("LANGSMITH_ENDPOINT", "https://api.smith.langchain.com"),
            api_key=os.getenv("LANGSMITH_API_KEY"),
        )
        logger.info(
            "LangSmith tracing ENABLED — project=%r endpoint=%r",
            os.getenv("LANGSMITH_PROJECT"),
            os.getenv("LANGSMITH_ENDPOINT"),
        )
    except Exception as exc:  # pragma: no cover
        logger.warning("LangSmith client init failed: %s — traces will be skipped.", exc)
        _tracing_enabled = False
else:
    logger.info("LangSmith tracing DISABLED.")


def is_tracing_enabled() -> bool:
    """Return True when LangSmith tracing is active."""
    return _tracing_enabled


def trace_metadata(
    *,
    session_id: Optional[str] = None,
    user_id: Optional[str] = None,
    subscription_type: Optional[str] = None,
    agent_label: Optional[str] = None,
    model_name: Optional[str] = None,
    endpoint: Optional[str] = None,
    extra: Optional[dict] = None,
) -> dict:
    """
    Build a ``metadata`` dict suitable for passing to @traceable via
    ``langsmith_extra={"metadata": trace_metadata(...)}`` or directly as
    the ``metadata`` kwarg in ``langsmith.trace()``.

    All parameters are optional — pass only what is known at the call site.

    Returns
    -------
    dict
        A flat metadata dict ready for LangSmith.  Always includes
        ``"app"`` and ``"environment"`` tags so every run can be
        filtered at a project level.
    """
    meta: dict = {
        "app": "NithiAI-LawAgent",
        "environment": os.getenv("ENVIRONMENT", "development"),
    }
    if session_id:
        meta["session_id"] = session_id
    if user_id:
        meta["user_id"] = user_id
    if subscription_type:
        meta["subscription_type"] = subscription_type
    if agent_label:
        meta["agent_label"] = agent_label
    if model_name:
        meta["model_name"] = model_name
    if endpoint:
        meta["endpoint"] = endpoint
    if extra:
        meta.update(extra)
    return meta


def build_tags(
    *,
    agent_label: Optional[str] = None,
    subscription_type: Optional[str] = None,
    node: Optional[str] = None,
    extra_tags: Optional[list] = None,
) -> list[str]:
    """
    Build a list of string tags for a LangSmith run.

    Tags make it easy to filter runs in the LangSmith UI
    (e.g. filter by "plan:pro" or "node:planner").

    Parameters
    ----------
    agent_label       : "standard", "pro", or "pro-reasoner"
    subscription_type : raw subscription type string from JWT payload
    node              : graph node name ("planner", "retriever", "generator")
    extra_tags        : additional arbitrary tags to append

    Returns
    -------
    list[str]
    """
    tags: list[str] = ["law-agent"]
    if agent_label:
        tags.append(f"plan:{agent_label}")
    if subscription_type:
        tags.append(f"sub:{subscription_type}")
    if node:
        tags.append(f"node:{node}")
    if extra_tags:
        tags.extend(extra_tags)
    return tags
