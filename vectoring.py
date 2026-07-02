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
from core.exceptions import (
    VectorStoreError,
    CollectionCreationError,
    EmbeddingError,
    EmbeddingDimensionMismatchError,
    DocumentLoadError,
)

logger = get_logger(__name__)


# ── Module-level singletons (created once, reused across all requests) ─────────
_qdrant_client: Optional["QdrantClient"] = None
_embedding_model: Optional["GoogleGenerativeAIEmbeddings"] = None


def _get_qdrant_client() -> "QdrantClient":
    """Return the shared QdrantClient, creating it on first call.

    When QDRANT_API_KEY is set in config the client authenticates with Qdrant;
    otherwise it connects without authentication (safe for Docker-internal usage).

    Raises:
        VectorStoreError: If the Qdrant client cannot be created.
    """
    global _qdrant_client
    if _qdrant_client is None:
        logger.info(
            "Creating shared QdrantClient → %s (auth=%s)",
            config.QDRANT_URL, "yes" if config.QDRANT_API_KEY else "no",
        )
        try:
            _qdrant_client = QdrantClient(
                url=config.QDRANT_URL,
                api_key=config.QDRANT_API_KEY,  # None → no auth header sent
            )
            logger.info("QdrantClient created successfully.")
        except Exception as exc:
            logger.error("Failed to create QdrantClient (url=%s): %s", config.QDRANT_URL, exc, exc_info=True)
            raise VectorStoreError(
                f"Cannot connect to Qdrant at '{config.QDRANT_URL}': {exc}"
            ) from exc
    return _qdrant_client


def _get_embedding_model() -> "GoogleGenerativeAIEmbeddings":
    """Return the shared embedding model, creating it on first call.

    Raises:
        EmbeddingError: If the embedding model cannot be instantiated.
    """
    global _embedding_model
    if _embedding_model is None:
        logger.info("Creating shared GoogleGenerativeAIEmbeddings (%s)", config.EMBEDDING_MODEL_NAME)
        try:
            _embedding_model = GoogleGenerativeAIEmbeddings(
                model=config.EMBEDDING_MODEL_NAME,
                google_api_key=config.GOOGLE_API_KEY,
            )
            logger.info("Embedding model created successfully.")
        except Exception as exc:
            logger.error(
                "Failed to create embedding model (%s): %s",
                config.EMBEDDING_MODEL_NAME, exc, exc_info=True,
            )
            raise EmbeddingError(
                f"Cannot initialise embedding model '{config.EMBEDDING_MODEL_NAME}': {exc}"
            ) from exc
    return _embedding_model


class VectorStore:
    def __init__(self, collection_name: str):
        if not collection_name:
            raise ValueError("collection_name must be provided")

        logger.info("Initializing VectorStore for collection '%s'", collection_name)

        self.collection_name = collection_name

        # Reuse shared singletons — no reconnection on every request
        self.client = _get_qdrant_client()
        self.embedding_model = _get_embedding_model()

        # Use VECTOR_SIZE from config — avoids a redundant embed_query("test") API call
        self.vector_size = config.VECTOR_SIZE
        logger.debug(
            "VectorStore('%s') using vector_size=%d from config",
            collection_name, self.vector_size,
        )

        self._ensure_collection_exists()

    def _ensure_collection_exists(self) -> None:
        """Create the Qdrant collection if it does not already exist.

        Raises:
            CollectionCreationError: If the collection cannot be created.
        """
        try:
            exists = self.client.collection_exists(self.collection_name)
        except Exception as exc:
            logger.error(
                "Failed to check existence of collection '%s': %s",
                self.collection_name, exc, exc_info=True,
            )
            raise VectorStoreError(
                f"Cannot check existence of collection '{self.collection_name}': {exc}"
            ) from exc

        if not exists:
            logger.info("Creating collection '%s'...", self.collection_name)
            try:
                self.client.create_collection(
                    collection_name=self.collection_name,
                    vectors_config=VectorParams(
                        size=self.vector_size,
                        distance=Distance.COSINE,
                    ),
                )
                logger.info("Collection '%s' created successfully.", self.collection_name)
            except Exception as exc:
                logger.error(
                    "Failed to create collection '%s': %s",
                    self.collection_name, exc, exc_info=True,
                )
                raise CollectionCreationError(
                    f"Cannot create collection '{self.collection_name}': {exc}"
                ) from exc
        else:
            logger.info("Collection '%s' already exists.", self.collection_name)

    def load_documents(self, file_path: str) -> List[Document]:
        """Load a PDF file and return its pages as LangChain Documents.

        Raises:
            DocumentLoadError: If the file is not found or cannot be parsed.
        """
        logger.info("Loading PDF: %s", file_path)
        try:
            loader = PyPDFLoader(file_path)
            documents = loader.load()
        except FileNotFoundError as exc:
            logger.error("PDF not found: %s", file_path, exc_info=True)
            raise DocumentLoadError(f"PDF file not found: '{file_path}'") from exc
        except Exception as exc:
            logger.error("Failed to load PDF '%s': %s", file_path, exc, exc_info=True)
            raise DocumentLoadError(f"Cannot load PDF '{file_path}': {exc}") from exc

        logger.info("Loaded %d document(s) from '%s'", len(documents), file_path)
        return documents

    def split_documents(self, documents: List[Document]) -> List[Document]:
        """Split documents into chunks using a recursive character splitter."""
        if not documents:
            logger.warning("split_documents() called with empty document list — returning [].")
            return []

        logger.info("Splitting %d document(s)...", len(documents))
        try:
            text_splitter = RecursiveCharacterTextSplitter(
                chunk_size=config.CHUNK_SIZE or 1000,
                chunk_overlap=config.CHUNK_OVERLAP or 200,
            )
            texts = text_splitter.split_documents(documents)
        except Exception as exc:
            logger.error("Failed to split documents: %s", exc, exc_info=True)
            raise DocumentLoadError(f"Cannot split documents: {exc}") from exc

        logger.info("Created %d chunk(s)", len(texts))
        return texts

    def index_documents(self, texts: List[Document]) -> None:
        """Embed and upsert documents into Qdrant.

        Raises:
            EmbeddingError: If embedding generation fails.
            EmbeddingDimensionMismatchError: If the returned vector size is wrong.
            VectorStoreError: If upserting into Qdrant fails.
        """
        if not texts:
            logger.warning("index_documents() called with empty text list — nothing to index.")
            return

        logger.info("Indexing %d chunk(s) into '%s'...", len(texts), self.collection_name)

        ids = [str(uuid4()) for _ in texts]
        contents = [t.page_content for t in texts]

        # Generate embeddings
        logger.debug("Generating embeddings for %d chunk(s)...", len(contents))
        try:
            vectors = self.embedding_model.embed_documents(contents)
        except Exception as exc:
            logger.error(
                "Embedding generation failed for collection '%s': %s",
                self.collection_name, exc, exc_info=True,
            )
            raise EmbeddingError(
                f"Cannot generate embeddings for collection '{self.collection_name}': {exc}"
            ) from exc

        logger.info("Generated %d embedding(s).", len(vectors))

        # Safety check — vector dimension must match collection config
        if vectors and len(vectors[0]) != self.vector_size:
            raise EmbeddingDimensionMismatchError(
                f"Embedding dimension mismatch for collection '{self.collection_name}': "
                f"expected {self.vector_size}, got {len(vectors[0])}."
            )

        # Build points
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

        # Upsert into Qdrant in batches
        batch_size = 100
        total_batches = (len(points) + batch_size - 1) // batch_size
        for batch_idx, i in enumerate(range(0, len(points), batch_size), start=1):
            batch = points[i : i + batch_size]
            logger.debug(
                "Upserting batch %d/%d (%d points) into '%s'...",
                batch_idx, total_batches, len(batch), self.collection_name,
            )
            try:
                self.client.upsert(
                    collection_name=self.collection_name,
                    points=batch,
                )
            except Exception as exc:
                logger.error(
                    "Upsert failed for batch %d/%d in collection '%s': %s",
                    batch_idx, total_batches, self.collection_name, exc, exc_info=True,
                )
                raise VectorStoreError(
                    f"Upsert failed (batch {batch_idx}/{total_batches}) "
                    f"for collection '{self.collection_name}': {exc}"
                ) from exc

        logger.info("Indexing completed successfully for collection '%s'.", self.collection_name)

        try:
            count = self.client.count(collection_name=self.collection_name)
            logger.info("Total vectors in '%s': %s", self.collection_name, count)
        except Exception as exc:
            # Non-fatal — just log the warning
            logger.warning(
                "Could not fetch vector count for '%s' after indexing: %s",
                self.collection_name, exc,
            )

    def search(self, query: str, limit: int = 5) -> str:
        """Embed a query and return the top matching law extracts as a formatted string.

        Returns a safe fallback string on error so LangChain tools degrade gracefully
        rather than crashing the agent mid-stream.
        """
        if not query.strip():
            logger.warning("search() called with empty query for collection '%s'.", self.collection_name)
            return "Empty query."

        logger.info(
            "Searching collection '%s' | query=%r | limit=%d",
            self.collection_name, query, limit,
        )

        # Embed the query
        try:
            query_vector = self.embedding_model.embed_query(query)
        except Exception as exc:
            logger.error(
                "Failed to embed search query for collection '%s': %s",
                self.collection_name, exc, exc_info=True,
            )
            return "Unable to retrieve legal documents at this time (embedding error)."

        # Search Qdrant
        try:
            results = self.client.query_points(
                collection_name=self.collection_name,
                query=query_vector,
                limit=limit,
                with_payload=True,
            ).points
        except Exception as exc:
            logger.error(
                "Qdrant search failed for collection '%s': %s",
                self.collection_name, exc, exc_info=True,
            )
            return "Unable to retrieve legal documents at this time (search error)."

        logger.info(
            "Found %d result(s) in collection '%s'.",
            len(results), self.collection_name,
        )

        if not results:
            return "No relevant legal documents found."

        # Format results for the LLM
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
        logger.debug(
            "Formatted search output for '%s': %d char(s).",
            self.collection_name, len(final_output),
        )
        return final_output