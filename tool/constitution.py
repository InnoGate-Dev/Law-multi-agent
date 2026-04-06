from langchain.tools import tool 

from vectoring import VectorStore
from config import config

vector_store = VectorStore(collection_name=config.CONSTITUTION_COLLECTION_NAME)

@tool(response_format="content_and_artifact")
def retrieve_from_constitution(query: str) :
    """Retrieve information from the constitution based on the query."""
    results = vector_store.search(query)
    return results, results