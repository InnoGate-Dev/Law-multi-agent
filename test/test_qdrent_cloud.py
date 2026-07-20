import sys
import os
import socket

# Force IPv4 to prevent httpx IPv6 resolution stalls causing query hangs
old_getaddrinfo = socket.getaddrinfo
def new_getaddrinfo(*args, **kwargs):
    responses = old_getaddrinfo(*args, **kwargs)
    return [response for response in responses if response[0] == socket.AF_INET]
socket.getaddrinfo = new_getaddrinfo

# Ensure project root is on the path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dotenv import load_dotenv
load_dotenv()

from config import config
from qdrant_client import QdrantClient
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from vectoring import VectorStore

def main():
    print("=== Testing Qdrant Cloud & Embeddings Connection ===")
    print(f"Qdrant URL: {config.QDRANT_URL}")
    print(f"Embedding Model: {config.EMBEDDING_MODEL_NAME}")
    print(f"Vector Size: {config.VECTOR_SIZE}")
    
    # 1. Test Qdrant Connection
    print("\n1. Connecting to Qdrant Client...")
    client = QdrantClient(url=config.QDRANT_URL, api_key=config.QDRANT_API_KEY)
    
    try:
        collections_response = client.get_collections()
        collections = [c.name for c in collections_response.collections]
        print(f"✓ Connected successfully!")
        print(f"Found collections: {collections}")
    except Exception as e:
        print(f"✗ Failed to connect to Qdrant: {e}")
        return

    # 2. Test Embedding Model Connection
    print("\n2. Connecting to Google Generative AI Embeddings...")
    try:
        embeddings = GoogleGenerativeAIEmbeddings(
            model=config.EMBEDDING_MODEL_NAME,
            google_api_key=config.GOOGLE_API_KEY,
            output_dimensionality=config.VECTOR_SIZE,
        )
        test_vec = embeddings.embed_query("Sri Lanka Constitution")
        print(f"✓ Generated test embedding successfully!")
        print(f"Embedding Dimension: {len(test_vec)}")
    except Exception as e:
        print(f"✗ Failed to generate embeddings: {e}")
        return

    # 3. Test Vector Store Search
    print("\n3. Testing End-to-End Search on Constitution Collection...")
    try:
        collection_name = config.CONSTITUTION_COLLECTION_NAME
        print(f"Using Collection: {collection_name}")
        
        # Check if the collection exists and has points
        if collection_name in collections:
            count_info = client.count(collection_name=collection_name)
            print(f"Total points in collection '{collection_name}': {count_info.count}")
            
            store = VectorStore(collection_name=collection_name)
            query = "basic fundamental rights"
            print(f"Running search for: '{query}'")
            results = store.search(query=query, limit=2)
            print("\n--- Search Results Output ---")
            print(results)
            print("-----------------------------")
            print("✓ Search test complete!")
        else:
            print(f"⚠ Collection '{collection_name}' does not exist in the database.")
    except Exception as e:
        print(f"✗ Failed running search: {e}")

if __name__ == "__main__":
    main()