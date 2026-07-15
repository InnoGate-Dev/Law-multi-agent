from typing import List, Optional
from uuid import uuid4

from langchain_community.document_loaders import PyPDFLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from langchain_core.documents import Document

from qdrant_client import QdrantClient
from qdrant_client.models import PointStruct, VectorParams, Distance

from config import config
from core.logger import get_logger

import socket

# Force IPv4 to prevent httpx IPv6 resolution stalls causing query hangs
old_getaddrinfo = socket.getaddrinfo
def new_getaddrinfo(*args, **kwargs):
    responses = old_getaddrinfo(*args, **kwargs)
    return [response for response in responses if response[0] == socket.AF_INET]
socket.getaddrinfo = new_getaddrinfo

logger = get_logger(__name__)


# ── Module-level singletons (created once, reused across all requests) ─────────
_qdrant_client: Optional["QdrantClient"] = None
_embedding_model: Optional["GoogleGenerativeAIEmbeddings"] = None


def _get_qdrant_client() -> "QdrantClient":
    """Return the shared QdrantClient, creating it on first call."""
    global _qdrant_client
    if _qdrant_client is None:
        logger.info("Creating shared QdrantClient → %s (auth=%s)", config.QDRANT_URL, "yes" if config.QDRANT_API_KEY else "no")
        _qdrant_client = QdrantClient(url=config.QDRANT_URL, api_key=config.QDRANT_API_KEY)
    return _qdrant_client


def _get_embedding_model() -> "GoogleGenerativeAIEmbeddings":
    """Return the shared embedding model, creating it on first call."""
    global _embedding_model
    if _embedding_model is None:
        logger.info("Creating shared GoogleGenerativeAIEmbeddings (%s)", config.EMBEDDING_MODEL_NAME)
        _embedding_model = GoogleGenerativeAIEmbeddings(
            model=config.EMBEDDING_MODEL_NAME,
            google_api_key=config.GOOGLE_API_KEY,
            output_dimensionality=config.VECTOR_SIZE,
        )
    return _embedding_model


class VectorStore:
    def __init__(self, collection_name: str):
        if not collection_name:
            raise ValueError("collection_name must be provided")

        logger.info("Initializing VectorStore for collection '%s'", collection_name)

        self.collection_name = collection_name

        # ✅ Reuse shared singletons — no reconnection on every request
        self.client = _get_qdrant_client()
        self.embedding_model = _get_embedding_model()

        # ✅ Use VECTOR_SIZE from config — avoids a redundant embed_query("test") API call
        self.vector_size = config.VECTOR_SIZE
        logger.debug("VectorStore('%s') using vector_size=%d from config", collection_name, self.vector_size)

        self._ensure_collection_exists()

    def _ensure_collection_exists(self):
        if not self.client.collection_exists(self.collection_name):
            logger.info("Creating collection '%s'...", self.collection_name)

            self.client.create_collection(
                collection_name=self.collection_name,
                vectors_config=VectorParams(
                    size=self.vector_size,
                    distance=Distance.COSINE,
                ),
            )

            logger.info("Collection created successfully.")
        else:
            logger.info("Collection '%s' already exists.", self.collection_name)

    def load_documents(self, file_path: str) -> List[Document]:
        logger.info("Loading PDF: %s", file_path)

        loader = PyPDFLoader(file_path)
        documents = loader.load()

        logger.info("Loaded %d document(s)", len(documents))
        return documents


    def split_documents(self, documents: List[Document]) -> List[Document]:
        logger.info("Splitting documents...")

        text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=config.CHUNK_SIZE or 1000,
            chunk_overlap=config.CHUNK_OVERLAP or 200,
        )

        texts = text_splitter.split_documents(documents)

        logger.info("Created %d chunks", len(texts))
        return texts

    def index_documents(self, texts: List[Document]):
        if not texts:
            logger.warning("No texts to index.")
            return

        logger.info("Indexing %d chunks...", len(texts))

        ids = [str(uuid4()) for _ in texts]
        contents = [t.page_content for t in texts]

        # 🔥 Generate embeddings
        vectors = self.embedding_model.embed_documents(contents)

        logger.info("Generated %d embeddings", len(vectors))

        # 🔍 Safety check
        if len(vectors[0]) != self.vector_size:
            raise ValueError("Embedding dimension mismatch!")

        # 🔥 Upsert into Qdrant in batches
        points = [
            PointStruct(
                id=id_,
                vector=vec,
                payload={
                    "page_content": text.page_content,
                    "metadata": text.metadata,
                },
            )
            for id_, vec, text in zip(ids, vectors, texts)
        ]
        
        batch_size = 100
        for i in range(0, len(points), batch_size):
            batch = points[i:i+batch_size]
            self.client.upsert(
                collection_name=self.collection_name,
                points=batch,
            )

        logger.info("Indexing completed successfully.")

        # Debug count
        count = self.client.count(collection_name=self.collection_name)
        logger.info("Total vectors in '%s': %s", self.collection_name, count)

    # ---------------------------
    # 🔍 SEARCH (FIXED)
    # ---------------------------
    def search(self, query: str, limit: int = 5) -> str:
        logger.info("Searching for: %s", query)
        print(f"\n[DEBUG] Executing search in collection: {self.collection_name}")
        print(f"[DEBUG] Search Query: {query}")

        if not query.strip():
            print("[DEBUG] Query is empty!")
            return "Empty query."

        # 🔥 Embed query
        print("[DEBUG] Embedding query...")
        query_vector = self.embedding_model.embed_query(query)
        print(f"[DEBUG] Embedded query vector dimension: {len(query_vector)}")

        # 🔥 Search Qdrant
        print("[DEBUG] Querying Qdrant...")
        results = self.client.query_points(
            collection_name=self.collection_name,
            query=query_vector,
            limit=limit,
            with_payload=True,
        ).points
        print(f"[DEBUG] search results =====> Found {len(results)} results")
        print(results)
        logger.info("Found %d results", len(results))

        # ❌ No results
        if not results:
            return "No relevant legal documents found."

        # ✅ Format for LLM (CRITICAL FIX)
        formatted_results = []

        for i, r in enumerate(results):
            content = r.payload.get("page_content", "")
            metadata = r.payload.get("metadata", {})

            preview = content[:100].replace("\n", " ")
            logger.debug("Result %d | score=%.4f | %s", i, r.score, preview)

            formatted_results.append(
                f"LAW EXTRACT:\n{content}\n\nREFERENCE:\n{metadata}"
            )

        final_output = "\n\n---\n\n".join(formatted_results)

        logger.debug("Final formatted output length: %d chars", len(final_output))

        return final_output