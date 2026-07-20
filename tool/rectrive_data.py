from langchain.tools import tool

from vectoring import VectorStore
from config import config
from core.logger import get_logger

logger = get_logger(__name__)

_vector_stores = {}

def get_vector_store(name: str):
    if name not in _vector_stores:
        _vector_stores[name] = VectorStore(collection_name=name)
    return _vector_stores[name]

@tool
def retrieve_from_civil_law(query: str):
    """Retrieve information from Sri Lankan civil law documents based on the query."""
    print(f"\n[TOOL] retrieve_from_civil_law | INPUT QUERY: {query}")
    logger.info("Tool called: retrieve_from_civil_law | query=%r", query)
    store = get_vector_store(config.CIVIL_COLLECTION_NAME)
    results = store.search(query)
    print(f"[TOOL] retrieve_from_civil_law | OUTPUT RESULTS:\n{results}\n")
    logger.debug("retrieve_from_civil_law — %d char(s) returned", len(results))
    return results


@tool
def retrieve_from_roman_dutch_law(query: str):
    """Retrieve information from Roman-Dutch law as applied in Sri Lanka based on the query."""
    print(f"\n[TOOL] retrieve_from_roman_dutch_law | INPUT QUERY: {query}")
    logger.info("Tool called: retrieve_from_roman_dutch_law | query=%r", query)
    store = get_vector_store(config.ROMAN_COLLECTION_NAME)
    results = store.search(query)
    print(f"[TOOL] retrieve_from_roman_dutch_law | OUTPUT RESULTS:\n{results}\n")
    logger.debug("retrieve_from_roman_dutch_law — %d char(s) returned", len(results))
    return results


@tool
def retrieve_from_penal_code(query: str):
    """Retrieve information from penal codes in Sri Lanka based on the query."""
    print(f"\n[TOOL] retrieve_from_penal_code | INPUT QUERY: {query}")
    logger.info("Tool called: retrieve_from_penal_code | query=%r", query)
    store = get_vector_store(config.PENAL_CODE_COLLECTION_NAME)
    results = store.search(query)
    print(f"[TOOL] retrieve_from_penal_code | OUTPUT RESULTS:\n{results}\n")
    logger.debug("retrieve_from_penal_code — %d char(s) returned", len(results))
    return results


@tool
def retrieve_from_thesawalamai_law(query: str):
    """Retrieve information from Thesawalamai law (personal law for Tamils in Jaffna) based on the query."""
    print(f"\n[TOOL] retrieve_from_thesawalamai_law | INPUT QUERY: {query}")
    logger.info("Tool called: retrieve_from_thesawalamai_law | query=%r", query)
    store = get_vector_store(config.THESAWALAME_COLLECTION_NAME)
    results = store.search(query)
    print(f"[TOOL] retrieve_from_thesawalamai_law | OUTPUT RESULTS:\n{results}\n")
    logger.debug("retrieve_from_thesawalamai_law — %d char(s) returned", len(results))
    return results


@tool
def retrieve_from_muslim_law(query: str):
    """Retrieve information from Muslim personal law as applied in Sri Lanka based on the query."""
    print(f"\n[TOOL] retrieve_from_muslim_law | INPUT QUERY: {query}")
    logger.info("Tool called: retrieve_from_muslim_law | query=%r", query)
    store = get_vector_store(config.MUSLIM_COLLECTION_NAME)
    results = store.search(query)
    print(f"[TOOL] retrieve_from_muslim_law | OUTPUT RESULTS:\n{results}\n")
    logger.debug("retrieve_from_muslim_law — %d char(s) returned", len(results))
    return results


@tool
def retrieve_from_kandyan_law(query: str):
    """Retrieve information from Kandyan law (personal law for Kandyans in Sri Lanka) based on the query."""
    print(f"\n[TOOL] retrieve_from_kandyan_law | INPUT QUERY: {query}")
    logger.info("Tool called: retrieve_from_kandyan_law | query=%r", query)
    store = get_vector_store(config.KANDY_COLLECTION_NAME)
    results = store.search(query)
    print(f"[TOOL] retrieve_from_kandyan_law | OUTPUT RESULTS:\n{results}\n")
    logger.debug("retrieve_from_kandyan_law — %d char(s) returned", len(results))
    return results


@tool
def retrieve_from_criminal_law(query: str):
    """Retrieve information from Sri Lankan criminal law documents based on the query."""
    print(f"\n[TOOL] retrieve_from_criminal_law | INPUT QUERY: {query}")
    logger.info("Tool called: retrieve_from_criminal_law | query=%r", query)
    store = get_vector_store(config.CRIMINAL_COLLECTION_NAME)
    results = store.search(query)
    print(f"[TOOL] retrieve_from_criminal_law | OUTPUT RESULTS:\n{results}\n")
    logger.debug("retrieve_from_criminal_law — %d char(s) returned", len(results))
    return results


@tool
def retrieve_from_constitution(query: str):
    """Retrieve information from the constitution based on the query."""
    print(f"\n[TOOL] retrieve_from_constitution | INPUT QUERY: {query}")
    logger.info("Tool called: retrieve_from_constitution | query=%r", query)
    store = get_vector_store(config.CONSTITUTION_COLLECTION_NAME)
    results = store.search(query)
    print(f"[TOOL] retrieve_from_constitution | OUTPUT RESULTS:\n{results}\n")
    logger.debug("retrieve_from_constitution — %d char(s) returned", len(results))
    return results


@tool
def retrieve_from_evidence_law(query: str):
    """Retrieve information from the Sri Lanka Evidence Ordinance based on the query."""
    print(f"\n[TOOL] retrieve_from_evidence_law | INPUT QUERY: {query}")
    logger.info("Tool called: retrieve_from_evidence_law | query=%r", query)
    store = get_vector_store(config.EVIDENCE_COLLECTION_NAME)
    results = store.search(query)
    print(f"[TOOL] retrieve_from_evidence_law | OUTPUT RESULTS:\n{results}\n")
    logger.debug("retrieve_from_evidence_law — %d char(s) returned", len(results))
    return results