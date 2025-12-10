from langchain.tools import tool

from vectoring import VectorStore
from config import config

vector_store = VectorStore(collection_name=config.PANNAL_CODE_COLLECTION_NAME)

@tool(response_format="content_and_artifact")
def retrieve_panel_code(query: str):
    """Retrieve information from panle codes in Sri Lanka based on the query."""
    results = vector_store.search(query)
    return results, results
