"""
core/exceptions.py
------------------
Custom exception hierarchy for the LawAI agent.

Using specific exception types makes `except` clauses more precise
and allows callers to distinguish configuration issues from runtime
failures without matching on raw exception messages.

Usage
-----
    from core.exceptions import VectorStoreError, EmbeddingError

    try:
        results = store.search(query)
    except VectorStoreError as exc:
        logger.error("Vector search failed: %s", exc)
        return "Unable to retrieve legal documents at this time."
"""


class LawAgentError(Exception):
    """Base exception for all LawAI agent errors."""


# ── Configuration ─────────────────────────────────────────────────────────────

class ConfigError(LawAgentError):
    """Raised when a required environment variable or configuration value is
    missing or invalid at startup."""


# ── Vector Store / Qdrant ─────────────────────────────────────────────────────

class VectorStoreError(LawAgentError):
    """Raised when a Qdrant operation (connect, create collection, upsert,
    search) fails."""


class CollectionCreationError(VectorStoreError):
    """Raised when creating a Qdrant collection fails."""


# ── Embedding ─────────────────────────────────────────────────────────────────

class EmbeddingError(LawAgentError):
    """Raised when generating embeddings from the embedding model fails."""


class EmbeddingDimensionMismatchError(EmbeddingError):
    """Raised when the embedding dimension returned by the model does not
    match the expected vector size in config."""


# ── Document Loading / Splitting ──────────────────────────────────────────────

class DocumentLoadError(LawAgentError):
    """Raised when loading a PDF or other document source fails."""


# ── Agent Graph ───────────────────────────────────────────────────────────────

class AgentError(LawAgentError):
    """Raised when an agent node (planner, retriever, generator) fails during
    execution."""


class AgentInitialisationError(AgentError):
    """Raised when an agent (LLM chain / graph) cannot be initialised."""
