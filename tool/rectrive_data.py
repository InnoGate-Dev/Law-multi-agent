from langchain.tools import tool

from vectoring import VectorStore
from config import config
from core.logger import get_logger

logger = get_logger(__name__)

civil_law_vector_store = VectorStore(collection_name=config.CIVIL_COLLECTION_NAME)

@tool(response_format="content_and_artifact")
def retrieve_from_civil_law(query: str):
    """Retrieve information from Sri Lankan civil law documents based on the query."""
    logger.info("Tool called: retrieve_from_civil_law | query=%r", query)
    results = civil_law_vector_store.search(query)
    logger.debug("retrieve_from_civil_law — %d result(s) returned", len(results))
    return results, results


roman_dutch_law_vector_store = VectorStore(collection_name=config.ROMAN_COLLECTION_NAME)

@tool(response_format="content_and_artifact")
def retrieve_from_roman_dutch_law(query: str):
    """Retrieve information from Roman-Dutch law as applied in Sri Lanka based on the query."""
    logger.info("Tool called: retrieve_from_roman_dutch_law | query=%r", query)
    results = roman_dutch_law_vector_store.search(query)
    logger.debug("retrieve_from_roman_dutch_law — %d result(s) returned", len(results))
    return results, results


penal_code_vector_store = VectorStore(collection_name=config.PENAL_CODE_COLLECTION_NAME)

@tool(response_format="content_and_artifact")
def retrieve_from_penal_code(query: str):
    """Retrieve information from penal codes in Sri Lanka based on the query."""
    logger.info("Tool called: retrieve_from_penal_code | query=%r", query)
    results = penal_code_vector_store.search(query)
    logger.debug("retrieve_from_penal_code — %d result(s) returned", len(results))
    return results, results


thesawalamai_law_vector_store = VectorStore(collection_name=config.THESAWALAME_COLLECTION_NAME)

@tool(response_format="content_and_artifact")
def retrieve_from_thesawalamai_law(query: str):
    """Retrieve information from Thesawalamai law (personal law for Tamils in Jaffna) based on the query."""
    logger.info("Tool called: retrieve_from_thesawalamai_law | query=%r", query)
    results = thesawalamai_law_vector_store.search(query)
    logger.debug("retrieve_from_thesawalamai_law — %d result(s) returned", len(results))
    return results, results


muslim_law_vector_store = VectorStore(collection_name=config.MUSLIM_COLLECTION_NAME)

@tool(response_format="content_and_artifact")
def retrieve_from_muslim_law(query: str):
    """Retrieve information from Muslim personal law as applied in Sri Lanka based on the query."""
    logger.info("Tool called: retrieve_from_muslim_law | query=%r", query)
    results = muslim_law_vector_store.search(query)
    logger.debug("retrieve_from_muslim_law — %d result(s) returned", len(results))
    return results, results


kandyan_law_vector_store = VectorStore(collection_name=config.KANDY_COLLECTION_NAME)

@tool(response_format="content_and_artifact")
def retrieve_from_kandyan_law(query: str):
    """Retrieve information from Kandyan law (personal law for Kandyans in Sri Lanka) based on the query."""
    logger.info("Tool called: retrieve_from_kandyan_law | query=%r", query)
    results = kandyan_law_vector_store.search(query)
    logger.debug("retrieve_from_kandyan_law — %d result(s) returned", len(results))
    return results, results


english_law_vector_store = VectorStore(collection_name=config.ENGLISH_COLLECTION_NAME)

@tool(response_format="content_and_artifact")
def retrieve_from_english_law(query: str):
    """Retrieve information from English law as applied in Sri Lanka based on the query."""
    logger.info("Tool called: retrieve_from_english_law | query=%r", query)
    results = english_law_vector_store.search(query)
    logger.debug("retrieve_from_english_law — %d result(s) returned", len(results))
    return results, results


criminal_law_vector_store = VectorStore(collection_name=config.CRIMINAL_COLLECTION_NAME)

@tool(response_format="content_and_artifact")
def retrieve_from_criminal_law(query: str):
    """Retrieve information from Sri Lankan criminal law documents based on the query."""
    logger.info("Tool called: retrieve_from_criminal_law | query=%r", query)
    results = criminal_law_vector_store.search(query)
    logger.debug("retrieve_from_criminal_law — %d result(s) returned", len(results))
    return results, results


constitution_vector_store = VectorStore(collection_name=config.CONSTITUTION_COLLECTION_NAME)

@tool(response_format="content_and_artifact")
def retrieve_from_constitution(query: str):
    """Retrieve information from the constitution based on the query."""
    logger.info("Tool called: retrieve_from_constitution | query=%r", query)
    results = constitution_vector_store.search(query)
    logger.debug("retrieve_from_constitution — %d result(s) returned", len(results))
    return results, results