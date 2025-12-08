from langchain.tools import tool

from vectoring import VectorStore
from config import config

vector_store = VectorStore(collection_name=config.CIVIL_COLLECTION_NAME)

@tool(response_format="content_and_artifact")
def retrieve_from_civil_law(query: str):
    """Retrieve information from Sri Lankan civil law documents based on the query."""
    results = vector_store.search(query)
    return results, results
