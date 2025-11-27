import os
from dotenv import load_dotenv

load_dotenv()

# # Qdrant Configuration
QDRANT_URL = os.getenv("QDRANT_URL")
COLLECTION_NAME = os.getenv("COLLECTION_NAME", "sri_lanka_constitution") + "_v3"
VECTOR_SIZE = 1536 # int(os.getenv("VECTOR_SIZE", 1536))

# Embedding Configuration
EMBEDDING_MODEL_NAME = os.getenv("EMBEDDING_MODEL_NAME")
DEVICE = os.getenv("DEVICE")

# Text Splitting Configuration
CHUNK_SIZE = int(os.getenv("CHUNK_SIZE", 1000))
CHUNK_OVERLAP = int(os.getenv("CHUNK_OVERLAP", 100))

# Data Configuration
PDF_PATH = os.getenv("PDF_PATH", "data/constitution.pdf")
if not os.path.exists(PDF_PATH) and os.path.exists(os.path.join("data", PDF_PATH)):
    PDF_PATH = os.path.join("data", PDF_PATH)


MODEL_NAME = os.getenv("MODEL_NAME")

OPEN_AI_API_KEY = os.getenv("OPEN_AI_API_KEY")