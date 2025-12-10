from langchain.tools import tool

from vectoring import VectorStore
from config import config

vector_store = VectorStore(collection_name=config.KANDY_COLLECTION_NAME)

@tool(response_format="content_and_artifact")
def retrieve_from_kandyan_law(query: str):
    """Retrieve information from Kandyan law (personal law for Kandyans in Sri Lanka) based on the query."""
    results = vector_store.search(query)
    return results, results
