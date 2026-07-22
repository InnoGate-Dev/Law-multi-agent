from langchain.tools import tool

from vectoring import VectorStore
from config import config
from core.logger import get_logger
from core.exceptions import VectorStoreError

logger = get_logger(__name__)

_vector_stores: dict[str, VectorStore] = {}


def get_vector_store(name: str) -> VectorStore:
    """Return (or lazily create) the singleton VectorStore for *name*.

    Raises:
        VectorStoreError: If the VectorStore cannot be initialised.
    """
    if name not in _vector_stores:
        logger.info("Initialising VectorStore for collection '%s'...", name)
        try:
            _vector_stores[name] = VectorStore(collection_name=name)
            logger.info("VectorStore for '%s' ready.", name)
        except VectorStoreError:
            # Already logged inside VectorStore — re-raise so caller knows
            raise
        except Exception as exc:
            logger.error(
                "Unexpected error initialising VectorStore for '%s': %s",
                name, exc, exc_info=True,
            )
            raise VectorStoreError(
                f"Cannot initialise VectorStore for collection '{name}': {exc}"
            ) from exc
    return _vector_stores[name]


# ── Tool helper ──────────────────────────────────────────────────────────────

def _safe_retrieve(collection_name: str, query: str, tool_name: str) -> str:
    """Shared implementation for all retrieve_* tools.

    Returns a safe fallback string on any error so the LangGraph agent can
    continue reasoning instead of aborting mid-stream.
    """
    logger.info("Tool called: %s | query=%r", tool_name, query)
    try:
        store = get_vector_store(collection_name)
        results = store.search(query)
        logger.debug("%s — %d char(s) returned", tool_name, len(results))
        return results
    except VectorStoreError as exc:
        logger.error("%s — VectorStoreError: %s", tool_name, exc, exc_info=True)
        return "Unable to retrieve legal documents at this time. Please try again."
    except Exception as exc:
        logger.error(
            "%s — Unexpected error during retrieval: %s", tool_name, exc, exc_info=True
        )
        return "An unexpected error occurred while searching legal documents."


# ── Retrieval tools ──────────────────────────────────────────────────────────

@tool
def retrieve_from_civil_law(query: str) -> str:
    """Retrieve information from Sri Lankan civil law documents based on the query."""
    # logger.info("Tool called: retrieve_from_civil_law | query=%r", query)
    store = get_vector_store(config.CIVIL_COLLECTION_NAME)
    results = store.search(query)
    # logger.debug("retrieve_from_civil_law | OUTPUT RESULTS:\n%s", results)
    logger.debug("retrieve_from_civil_law — %d char(s) returned", len(results))
    return results


@tool
def retrieve_from_roman_dutch_law(query: str) -> str:
    """Retrieve information from Roman-Dutch law as applied in Sri Lanka based on the query."""
    # logger.info("Tool called: retrieve_from_roman_dutch_law | query=%r", query)
    store = get_vector_store(config.ROMAN_COLLECTION_NAME)
    results = store.search(query)
    # logger.debug("retrieve_from_roman_dutch_law | OUTPUT RESULTS:\n%s", results)
    logger.debug("retrieve_from_roman_dutch_law — %d char(s) returned", len(results))
    return results


@tool
def retrieve_from_penal_code(query: str) -> str:
    """Retrieve information from penal codes in Sri Lanka based on the query."""
    # logger.info("Tool called: retrieve_from_penal_code | query=%r", query)
    store = get_vector_store(config.PENAL_CODE_COLLECTION_NAME)
    results = store.search(query)
    # logger.debug("retrieve_from_penal_code | OUTPUT RESULTS:\n%s", results)
    logger.debug("retrieve_from_penal_code — %d char(s) returned", len(results))
    return results


@tool
def retrieve_from_thesawalamai_law(query: str) -> str:
    """Retrieve information from Thesawalamai law (personal law for Tamils in Jaffna) based on the query."""
    # logger.info("Tool called: retrieve_from_thesawalamai_law | query=%r", query)
    store = get_vector_store(config.THESAWALAME_COLLECTION_NAME)
    results = store.search(query)
    # logger.debug("retrieve_from_thesawalamai_law | OUTPUT RESULTS:\n%s", results)
    logger.debug("retrieve_from_thesawalamai_law — %d char(s) returned", len(results))
    return results


@tool
def retrieve_from_muslim_law(query: str) -> str:
    """Retrieve information from Muslim personal law as applied in Sri Lanka based on the query."""
    # logger.info("Tool called: retrieve_from_muslim_law | query=%r", query)
    store = get_vector_store(config.MUSLIM_COLLECTION_NAME)
    results = store.search(query)
    # logger.debug("retrieve_from_muslim_law | OUTPUT RESULTS:\n%s", results)
    logger.debug("retrieve_from_muslim_law — %d char(s) returned", len(results))
    return results


@tool
def retrieve_from_kandyan_law(query: str) -> str:
    """Retrieve information from Kandyan law (personal law for Kandyans in Sri Lanka) based on the query."""
    # logger.info("Tool called: retrieve_from_kandyan_law | query=%r", query)
    store = get_vector_store(config.KANDY_COLLECTION_NAME)
    results = store.search(query)
    # logger.debug("retrieve_from_kandyan_law | OUTPUT RESULTS:\n%s", results)
    logger.debug("retrieve_from_kandyan_law — %d char(s) returned", len(results))
    return results


@tool
def retrieve_from_criminal_law(query: str) -> str:
    """Retrieve information from Sri Lankan criminal law documents based on the query."""
    # logger.info("Tool called: retrieve_from_criminal_law | query=%r", query)
    store = get_vector_store(config.CRIMINAL_COLLECTION_NAME)
    results = store.search(query)
    # logger.debug("retrieve_from_criminal_law | OUTPUT RESULTS:\n%s", results)
    logger.debug("retrieve_from_criminal_law — %d char(s) returned", len(results))
    return results


@tool
def retrieve_from_constitution(query: str) -> str:
    """Retrieve information from the constitution based on the query."""
    # logger.info("Tool called: retrieve_from_constitution | query=%r", query)
    store = get_vector_store(config.CONSTITUTION_COLLECTION_NAME)
    results = store.search(query)
    # logger.debug("retrieve_from_constitution | OUTPUT RESULTS:\n%s", results)
    logger.debug("retrieve_from_constitution — %d char(s) returned", len(results))
    return results


@tool
def retrieve_from_evidence_law(query: str) -> str:
    """Retrieve information from the Sri Lanka Evidence Ordinance based on the query."""
    # logger.info("Tool called: retrieve_from_evidence_law | query=%r", query)
    store = get_vector_store(config.EVIDENCE_COLLECTION_NAME)
    results = store.search(query)
    # logger.debug("retrieve_from_evidence_law | OUTPUT RESULTS:\n%s", results)
    logger.debug("retrieve_from_evidence_law — %d char(s) returned", len(results))
    return results
