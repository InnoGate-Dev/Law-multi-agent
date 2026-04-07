from typing import List, Dict, Any, Optional
from uuid import uuid4
from langchain_community.document_loaders import PyPDFLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from langchain_core.documents import Document
from qdrant_client import QdrantClient
from qdrant_client.models import PointStruct, VectorParams, Distance
from config import config
from core.logger import get_logger

logger = get_logger(__name__)

logger.debug("vectoring.py module loaded")
logger.debug("Using QDRANT_URL: %s", config.QDRANT_URL)
logger.debug("Using EMBEDDING_MODEL_NAME: %s", config.EMBEDDING_MODEL_NAME)
logger.debug("VECTOR_SIZE: %s", config.VECTOR_SIZE)
logger.debug("CHUNK_SIZE: %s | CHUNK_OVERLAP: %s", config.CHUNK_SIZE, config.CHUNK_OVERLAP)


class VectorStore:
    def __init__(self, collection_name: Optional[str] = None):
        logger.debug("VectorStore.__init__ called with collection_name='%s'", collection_name)
        self.client = QdrantClient(config.QDRANT_URL)
        logger.info("QdrantClient initialised at %s", config.QDRANT_URL)

        self.embedding_model = GoogleGenerativeAIEmbeddings(
            model=config.EMBEDDING_MODEL_NAME, google_api_key=config.GOOGLE_API_KEY
        )
        logger.info("GoogleGenerativeAIEmbeddings initialised (model=%s)", config.EMBEDDING_MODEL_NAME)

        self.collection_name = collection_name
        logger.debug("collection_name set to '%s'", self.collection_name)
        self._ensure_collection_exists()

    def _ensure_collection_exists(self):
        logger.debug("_ensure_collection_exists() — checking collection '%s'", self.collection_name)
        if not self.client.collection_exists(self.collection_name):
            logger.info("Collection '%s' does not exist — creating…", self.collection_name)
            self.client.create_collection(
                collection_name=self.collection_name,
                vectors_config=VectorParams(size=config.VECTOR_SIZE, distance=Distance.COSINE),
            )
            logger.info("Collection '%s' created successfully.", self.collection_name)
        else:
            logger.debug("Collection '%s' already exists — skipping creation.", self.collection_name)

    def load_documents(self, file_path: str) -> List[Document]:
        logger.info("Loading documents from '%s'", file_path)
        loader = PyPDFLoader(file_path, mode="single")
        documents = loader.load()
        logger.info("Loaded %d document(s) from '%s'", len(documents), file_path)
        for i, doc in enumerate(documents):
            logger.debug("doc[%d] — chars=%d, metadata=%s", i, len(doc.page_content), doc.metadata)
        return documents

    def split_documents(self, documents: List[Document]) -> List[Document]:
        logger.debug("split_documents() — input docs=%d", len(documents))
        text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=config.CHUNK_SIZE,
            chunk_overlap=config.CHUNK_OVERLAP,
        )
        texts = text_splitter.split_documents(documents)
        logger.info("Split %d document(s) into %d chunk(s)", len(documents), len(texts))
        if texts:
            logger.debug("First chunk preview: %r", texts[0].page_content[:120])
        return texts

    def index_documents(self, texts: List[Document], collection_name: str):
        logger.info("index_documents() — indexing %d chunk(s) into collection '%s'", len(texts), collection_name)
        if not texts:
            logger.warning("No texts to index — returning early.")
            return

        document_ids = [str(uuid4()) for _ in range(len(texts))]
        logger.debug("Generated %d UUIDs", len(document_ids))

        logger.info("Generating embeddings via GoogleGenerativeAIEmbeddings…")
        document_vectors = self.embedding_model.embed_documents(
            [t.page_content for t in texts]
        )
        logger.info(
            "Received %d embedding vector(s), each dim=%d",
            len(document_vectors),
            len(document_vectors[0]),
        )

        logger.info("Upserting %d point(s) to Qdrant collection '%s'…", len(texts), collection_name)
        self.client.upsert(
            collection_name=collection_name,
            points=[
                PointStruct(
                    id=doc_id,
                    vector=vec,
                    payload={"page_content": text.page_content, "metadata": text.metadata},
                )
                for doc_id, vec, text in zip(document_ids, document_vectors, texts)
            ],
        )
        logger.info("Upsert complete — %d point(s) stored in '%s'.", len(texts), collection_name)

    def search(self, query: str, limit: int = 3) -> List[Any]:
        logger.debug("search() — query=%r, limit=%d, collection='%s'", query, limit, self.collection_name)
        query_vector = self.embedding_model.embed_query(query)
        logger.debug("Query embedding generated — vector dim=%d", len(query_vector))

        search_result = self.client.query_points(
            collection_name=self.collection_name,
            query=query_vector,
            with_payload=True,
            limit=limit,
        ).points

        logger.info("Search returned %d result(s) for query %r", len(search_result), query)
        for i, point in enumerate(search_result):
            snippet = str(point.payload.get("page_content", ""))[:100]
            logger.debug("result[%d] score=%.4f | preview=%r", i, point.score, snippet)
        return search_result
