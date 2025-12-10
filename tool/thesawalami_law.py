from langchain.tools import tool

from vectoring import VectorStore
from config import config

vector_store = VectorStore(collection_name=config.THESAWALAME_COLLECTION_NAME)

@tool(response_format="content_and_artifact")
def retrieve_from_thesawalamai_law(query: str):
    """Retrieve information from Thesawalamai law (personal law for Tamils in Jaffna) based on the query."""
    results = vector_store.search(query)
    return results, results
