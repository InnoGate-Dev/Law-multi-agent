from langchain.tools import tool

from vectoring import VectorStore
from config import config

vector_store = VectorStore(collection_name=config.MUSLIM_COLLECTION_NAME)

@tool(response_format="content_and_artifact")
def retrieve_from_muslim_law(query: str):
    """Retrieve information from Muslim personal law as applied in Sri Lanka based on the query."""
    results = vector_store.search(query)
    return results, results
