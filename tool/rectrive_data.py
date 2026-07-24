from langchain.tools import tool
from langsmith import traceable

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


@tool
@traceable(
    name="retrieve_from_civil_law",
    run_type="tool",
    tags=["retrieval", "civil-law"],
    metadata={"collection": "civil_law", "law_domain": "civil"},
)
def retrieve_from_civil_law(query: str):
    """Retrieve information from Sri Lankan civil law documents based on the query."""
    logger.info("Tool called: retrieve_from_civil_law | query=%r", query)
    store = get_vector_store(config.CIVIL_COLLECTION_NAME)
    results = store.search(query)
    logger.debug("retrieve_from_civil_law — %d char(s) returned", len(results))
    return results


@tool
@traceable(
    name="retrieve_from_roman_dutch_law",
    run_type="tool",
    tags=["retrieval", "roman-dutch-law"],
    metadata={"collection": "roman_dutch_law", "law_domain": "roman_dutch"},
)
def retrieve_from_roman_dutch_law(query: str):
    """Retrieve information from Roman-Dutch law as applied in Sri Lanka based on the query."""
    logger.info("Tool called: retrieve_from_roman_dutch_law | query=%r", query)
    store = get_vector_store(config.ROMAN_COLLECTION_NAME)
    results = store.search(query)
    logger.debug("retrieve_from_roman_dutch_law — %d char(s) returned", len(results))
    return results


@tool
@traceable(
    name="retrieve_from_penal_code",
    run_type="tool",
    tags=["retrieval", "penal-code"],
    metadata={"collection": "penal_code", "law_domain": "penal"},
)
def retrieve_from_penal_code(query: str):
    """Retrieve information from penal codes in Sri Lanka based on the query."""
    logger.info("Tool called: retrieve_from_penal_code | query=%r", query)
    store = get_vector_store(config.PENAL_CODE_COLLECTION_NAME)
    results = store.search(query)
    logger.debug("retrieve_from_penal_code — %d char(s) returned", len(results))
    return results


@tool
@traceable(
    name="retrieve_from_thesawalamai_law",
    run_type="tool",
    tags=["retrieval", "thesawalamai-law"],
    metadata={"collection": "thesawalamai_law", "law_domain": "thesawalamai"},
)
def retrieve_from_thesawalamai_law(query: str):
    """Retrieve information from Thesawalamai law (personal law for Tamils in Jaffna) based on the query."""
    logger.info("Tool called: retrieve_from_thesawalamai_law | query=%r", query)
    store = get_vector_store(config.THESAWALAME_COLLECTION_NAME)
    results = store.search(query)
    logger.debug("retrieve_from_thesawalamai_law — %d char(s) returned", len(results))
    return results


@tool
@traceable(
    name="retrieve_from_muslim_law",
    run_type="tool",
    tags=["retrieval", "muslim-law"],
    metadata={"collection": "muslim_law", "law_domain": "muslim"},
)
def retrieve_from_muslim_law(query: str):
    """Retrieve information from Muslim personal law as applied in Sri Lanka based on the query."""
    logger.info("Tool called: retrieve_from_muslim_law | query=%r", query)
    store = get_vector_store(config.MUSLIM_COLLECTION_NAME)
    results = store.search(query)
    logger.debug("retrieve_from_muslim_law — %d char(s) returned", len(results))
    return results


@tool
@traceable(
    name="retrieve_from_kandyan_law",
    run_type="tool",
    tags=["retrieval", "kandyan-law"],
    metadata={"collection": "kandyan_law", "law_domain": "kandyan"},
)
def retrieve_from_kandyan_law(query: str):
    """Retrieve information from Kandyan law (personal law for Kandyans in Sri Lanka) based on the query."""
    logger.info("Tool called: retrieve_from_kandyan_law | query=%r", query)
    store = get_vector_store(config.KANDY_COLLECTION_NAME)
    results = store.search(query)
    logger.debug("retrieve_from_kandyan_law — %d char(s) returned", len(results))
    return results


@tool
@traceable(
    name="retrieve_from_criminal_law",
    run_type="tool",
    tags=["retrieval", "criminal-law"],
    metadata={"collection": "criminal_law", "law_domain": "criminal"},
)
def retrieve_from_criminal_law(query: str):
    """Retrieve information from Sri Lankan criminal law documents based on the query."""
    logger.info("Tool called: retrieve_from_criminal_law | query=%r", query)
    store = get_vector_store(config.CRIMINAL_COLLECTION_NAME)
    results = store.search(query)
    logger.debug("retrieve_from_criminal_law — %d char(s) returned", len(results))
    return results


@tool
@traceable(
    name="retrieve_from_constitution",
    run_type="tool",
    tags=["retrieval", "constitution"],
    metadata={"collection": "constitution", "law_domain": "constitutional"},
)
def retrieve_from_constitution(query: str):
    """Retrieve information from the constitution based on the query."""
    logger.info("Tool called: retrieve_from_constitution | query=%r", query)
    store = get_vector_store(config.CONSTITUTION_COLLECTION_NAME)
    results = store.search(query)
    logger.debug("retrieve_from_constitution — %d char(s) returned", len(results))
    return results


@tool
@traceable(
    name="retrieve_from_evidence_law",
    run_type="tool",
    tags=["retrieval", "evidence-law"],
    metadata={"collection": "evidence_law", "law_domain": "evidence"},
)
def retrieve_from_evidence_law(query: str):
    """Retrieve information from the Sri Lanka Evidence Ordinance based on the query."""
    logger.info("Tool called: retrieve_from_evidence_law | query=%r", query)
    store = get_vector_store(config.EVIDENCE_COLLECTION_NAME)
    results = store.search(query)
    logger.debug("retrieve_from_evidence_law — %d char(s) returned", len(results))
    return results
