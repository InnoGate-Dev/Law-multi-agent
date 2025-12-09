from langchain.tools import tool

from vectoring import VectorStore
from config import config

vector_store = VectorStore(collection_name=config.CRIMINAL_COLLECTION_NAME)

@tool(response_format="content_and_artifact")
def retrieve_from_criminal_law(query: str):
    """Retrieve information from Sri Lankan criminal law documents based on the query."""
    results = vector_store.search(query)
    return results, results
