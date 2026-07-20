from typing import List, Optional
from uuid import uuid4
import time
import re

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

    def _embed_with_retry(self, contents: List[str], max_retries: int = 8) -> List[List[float]]:
        """Embed a list of texts with automatic retry on 429 rate-limit errors."""
        for attempt in range(max_retries):
            try:
                return self.embedding_model.embed_documents(contents)
            except Exception as e:
                error_str = str(e)
                if "429" in error_str or "RESOURCE_EXHAUSTED" in error_str:
                    # Try to parse the exact retry delay from the API error message
                    wait_sec = 60.0  # default fallback
                    match = re.search(r'retry in (\d+\.?\d*)s', error_str)
                    if match:
                        wait_sec = float(match.group(1)) + 2.0  # small buffer
                    else:
                        # Exponential backoff: 60s, 90s, 135s …
                        wait_sec = min(60 * (1.5 ** attempt), 300)
                    logger.warning(
                        "Rate limit hit (attempt %d/%d). Waiting %.0fs before retry…",
                        attempt + 1, max_retries, wait_sec,
                    )
                    time.sleep(wait_sec)
                else:
                    raise
        raise RuntimeError(f"Embedding failed after {max_retries} retries due to rate limits.")

    def index_documents(self, texts: List[Document]):
        if not texts:
            logger.warning("No texts to index.")
            return

        logger.info("Indexing %d chunks...", len(texts))

        # ── Embed in small batches to stay within 100 req/min free-tier quota ──
        # Each embed_documents() call = 1 request regardless of batch size,
        # but batches of ~50 give a good balance of safety + throughput.
        EMBED_BATCH = 50
        all_vectors: List[List[float]] = []

        for batch_start in range(0, len(texts), EMBED_BATCH):
            batch_texts = texts[batch_start: batch_start + EMBED_BATCH]
            batch_contents = [t.page_content for t in batch_texts]

            logger.info(
                "Embedding chunks %d–%d of %d…",
                batch_start + 1,
                min(batch_start + EMBED_BATCH, len(texts)),
                len(texts),
            )

            batch_vectors = self._embed_with_retry(batch_contents)
            all_vectors.extend(batch_vectors)

            # Polite pause between batches to avoid burst rate-limiting
            if batch_start + EMBED_BATCH < len(texts):
                time.sleep(1.5)

        logger.info("Generated %d embeddings", len(all_vectors))

        # 🔍 Safety check
        if len(all_vectors[0]) != self.vector_size:
            raise ValueError(
                f"Embedding dimension mismatch! Got {len(all_vectors[0])}, expected {self.vector_size}"
            )

        ids = [str(uuid4()) for _ in texts]

        # 🔥 Upsert into Qdrant in batches of 100
        points = [
            PointStruct(
                id=id_,
                vector=vec,
                payload={
                    "page_content": text.page_content,
                    "metadata": text.metadata,
                },
            )
            for id_, vec, text in zip(ids, all_vectors, texts)
        ]

        upsert_batch = 100
        for i in range(0, len(points), upsert_batch):
            self.client.upsert(
                collection_name=self.collection_name,
                points=points[i: i + upsert_batch],
            )

        logger.info("Indexing completed successfully.")

        # Debug count
        count = self.client.count(collection_name=self.collection_name)
        logger.info("Total vectors in '%s': %s", self.collection_name, count)

    # ---------------------------
    # 🔍 SEARCH (FIXED)
    # ---------------------------
    def search(self, query: str, limit: int = 5) -> str:
        print("\n" + "="*50)
        print(f"☁️  [Qdrant Cloud DB] SEARCH INITIATED")
        print(f"  Collection: {self.collection_name}")
        print(f"  Query: '{query}'")
        print(f"  Limit: {limit}")
        print("="*50 + "\n")

        logger.info("Searching for: %s", query)

        if not query.strip():
            print("☁️  [Qdrant Cloud DB] Empty query provided.")
            return "Empty query."

        # 🔥 Embed query
        query_vector = self.embedding_model.embed_query(query)

        # 🔥 Search Qdrant
        results = self.client.query_points(
            collection_name=self.collection_name,
            query=query_vector,
            limit=limit,
            with_payload=True,
        ).points
        logger.info("Found %d results", len(results))

        print("\n" + "="*50)
        print(f"☁️  [Qdrant Cloud DB] SEARCH RESULTS FOUND: {len(results)}")

        # ❌ No results
        if not results:
            print("  No relevant legal documents found in this collection.")
            print("="*50 + "\n")
            return "No relevant legal documents found."

        # ✅ Format for LLM (CRITICAL FIX)
        formatted_results = []

        for i, r in enumerate(results):
            content = r.payload.get("page_content", "")
            metadata = r.payload.get("metadata", {})

            preview = content[:100].replace("\n", " ")
            print(f"  [{i+1}] Score: {r.score:.4f} | Metadata: {metadata}")
            print(f"      Preview: {content[:150].replace(chr(10), ' ')}...")
            
            logger.info("Result %d | score=%.4f | Preview: %s | Metadata: %s", i, r.score, preview, metadata)

            formatted_results.append(
                f"LAW EXTRACT:\n{content}\n\nREFERENCE:\n{metadata}"
            )

        final_output = "\n\n---\n\n".join(formatted_results)
        print("="*50 + "\n")

        logger.debug("Final formatted output length: %d chars", len(final_output))

        return final_output