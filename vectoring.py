import asyncio
from typing import List, Optional
from uuid import uuid4
from langsmith import traceable
from langchain_community.document_loaders import PyPDFLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_core.documents import Document

from qdrant_client import QdrantClient, AsyncQdrantClient
from qdrant_client.models import (
    PointStruct,
    VectorParams,
    Distance,
    Document as QdrantDocument,  # for server-side inference
)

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


# ── Qdrant Inference model (server-side, free, no rate limits) ────────────────
# Uses the "All MiniLM L6 v2" model enabled in Qdrant Cloud Inference UI.
# Model name: sentence-transformers/all-minilm-l6-v2
# Dimensionality: 384  ← must match VECTOR_SIZE in config
QDRANT_INFERENCE_MODEL = "sentence-transformers/all-minilm-l6-v2"


# ── Module-level singletons ────────────────────────────────────────────────────
_qdrant_client: Optional["QdrantClient"] = None
_async_qdrant_client: Optional["AsyncQdrantClient"] = None


def _get_qdrant_client() -> "QdrantClient":
    """Return the shared synchronous QdrantClient (used for indexing & startup)."""
    global _qdrant_client
    if _qdrant_client is None:
        logger.info(
            "Creating shared QdrantClient → %s (auth=%s)",
            config.QDRANT_URL,
            "yes" if config.QDRANT_API_KEY else "no",
        )
        _qdrant_client = QdrantClient(
            url=config.QDRANT_URL,
            api_key=config.QDRANT_API_KEY,
            check_compatibility=False,  # suppress version mismatch warning
            cloud_inference=True,       # use Qdrant Cloud server-side inference
        )
    return _qdrant_client


def _get_async_qdrant_client() -> "AsyncQdrantClient":
    """Return the shared AsyncQdrantClient (used for non-blocking search calls)."""
    global _async_qdrant_client
    if _async_qdrant_client is None:
        logger.info(
            "Creating shared AsyncQdrantClient → %s (auth=%s)",
            config.QDRANT_URL,
            "yes" if config.QDRANT_API_KEY else "no",
        )
        _async_qdrant_client = AsyncQdrantClient(
            url=config.QDRANT_URL,
            api_key=config.QDRANT_API_KEY,
            check_compatibility=False,
            cloud_inference=True,
        )
    return _async_qdrant_client


class VectorStore:
    def __init__(self, collection_name: str):
        if not collection_name:
            raise ValueError("collection_name must be provided")

        logger.info("Initializing VectorStore for collection '%s'", collection_name)

        self.collection_name = collection_name
        self.client = _get_qdrant_client()
        self.async_client = _get_async_qdrant_client()

        # Qdrant Inference model (server-side — no Google API calls)
        self.inference_model = QDRANT_INFERENCE_MODEL

        # Vector size must match the inference model dimensionality (384 for MiniLM L6 v2)
        self.vector_size = config.VECTOR_SIZE
        logger.debug(
            "VectorStore('%s') using Qdrant Inference model='%s', vector_size=%d",
            collection_name,
            self.inference_model,
            self.vector_size,
        )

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

            logger.info("Collection '%s' created successfully.", self.collection_name)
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
            chunk_overlap=config.CHUNK_OVERLAP or 100,
        )
        texts = text_splitter.split_documents(documents)
        logger.info("Created %d chunks", len(texts))
        return texts

    def index_documents(self, texts: List[Document]):
        """
        Upload documents using Qdrant server-side inference.
        Text is sent to Qdrant as-is; the inference model embeds it on the server.
        No Google API calls — no rate limits, no daily quotas.
        """
        if not texts:
            logger.warning("No texts to index.")
            return

        logger.info("Indexing %d chunks via Qdrant Inference (%s)…", len(texts), self.inference_model)

        # Build points using QdrantDocument for server-side embedding
        UPSERT_BATCH = 100
        total = len(texts)

        for batch_start in range(0, total, UPSERT_BATCH):
            batch = texts[batch_start: batch_start + UPSERT_BATCH]

            logger.info(
                "Upserting chunks %d–%d of %d…",
                batch_start + 1,
                min(batch_start + UPSERT_BATCH, total),
                total,
            )

            points = [
                PointStruct(
                    id=str(uuid4()),
                    # QdrantDocument tells Qdrant to embed this text server-side
                    vector=QdrantDocument(
                        text=doc.page_content,
                        model=self.inference_model,
                    ),
                    payload={
                        "page_content": doc.page_content,
                        "metadata": doc.metadata,
                    },
                )
                for doc in batch
            ]

            self.client.upsert(
                collection_name=self.collection_name,
                points=points,
            )

        logger.info("Indexing completed successfully.")

        # Debug count
        count = self.client.count(collection_name=self.collection_name)
        logger.info("Total vectors in '%s': %s", self.collection_name, count)

    # ---------------------------
    # 🔍 SEARCH (sync — kept for non-async contexts)
    # ---------------------------
    @traceable(run_type="retriever")
    def search(self, query: str, limit: int = 5) -> str:
        logger.info("☁️  [Qdrant Cloud DB] SEARCH INITIATED | Collection: %s | Query: '%s' | Limit: %d", self.collection_name, query, limit)

        if not query.strip():
            logger.warning("☁️  [Qdrant Cloud DB] Empty query provided.")
            return "Empty query."

        # Use Qdrant server-side inference for the query vector too
        results = self.client.query_points(
            collection_name=self.collection_name,
            query=QdrantDocument(
                text=query,
                model=self.inference_model,
            ),
            limit=limit,
            with_payload=True,
        ).points

        logger.info("☁️  [Qdrant Cloud DB] SEARCH RESULTS FOUND: %d", len(results))

        # ❌ No results
        if not results:
            logger.warning("No relevant legal documents found in collection: %s", self.collection_name)
            return "No relevant legal documents found."

        # ✅ Format for LLM
        formatted_results = []

        for i, r in enumerate(results):
            content = r.payload.get("page_content", "")
            metadata = r.payload.get("metadata", {})

            preview = content[:100].replace("\n", " ")

            logger.debug(
                "Result %d | score=%.4f | Preview: %s | Metadata: %s",
                i, r.score, preview, metadata,
            )

            formatted_results.append(
                f"LAW EXTRACT:\n{content}\n\nREFERENCE:\n{metadata}"
            )

        final_output = "\n\n---\n\n".join(formatted_results)

        logger.debug("Final formatted output length: %d chars", len(final_output))

        return final_output

    # ---------------------------
    # ⚡ ASYNC SEARCH
    # ---------------------------
    @traceable(run_type="retriever")
    async def async_search(self, query: str, limit: int = 5) -> str:
        """Non-blocking search — runs on the async Qdrant client so multiple
        collections can be queried in parallel with asyncio.gather()."""
        logger.info(
            "⚡ [Qdrant Async] SEARCH INITIATED | Collection: %s | Query: '%s' | Limit: %d",
            self.collection_name, query, limit,
        )

        if not query.strip():
            logger.warning("⚡ [Qdrant Async] Empty query provided.")
            return "Empty query."

        result = await self.async_client.query_points(
            collection_name=self.collection_name,
            query=QdrantDocument(
                text=query,
                model=self.inference_model,
            ),
            limit=limit,
            with_payload=True,
        )
        results = result.points

        logger.info("⚡ [Qdrant Async] SEARCH RESULTS FOUND: %d", len(results))

        if not results:
            logger.warning("No relevant legal documents found in collection: %s", self.collection_name)
            return "No relevant legal documents found."

        formatted_results = []
        for i, r in enumerate(results):
            content = r.payload.get("page_content", "")
            metadata = r.payload.get("metadata", {})
            preview = content[:100].replace("\n", " ")
            logger.debug(
                "Result %d | score=%.4f | Preview: %s | Metadata: %s",
                i, r.score, preview, metadata,
            )
            formatted_results.append(
                f"LAW EXTRACT:\n{content}\n\nREFERENCE:\n{metadata}"
            )

        final_output = "\n\n---\n\n".join(formatted_results)
        logger.debug("Final formatted output length: %d chars", len(final_output))
        return final_output
