from typing import List, Dict, Any, Optional
from uuid import uuid4
from langchain_community.document_loaders import PyPDFLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from langchain_core.documents import Document
from qdrant_client import QdrantClient
from qdrant_client.models import PointStruct, VectorParams, Distance
# from sentence_transformers import SentenceTransformer
from config import config

# embeddingClient = genai.client()

class VectorStore:
    def __init__(self, collection_name: Optional[str] = None):
        self.client = QdrantClient(config.QDRANT_URL)
        self.embedding_model = GoogleGenerativeAIEmbeddings(
            model=config.EMBEDDING_MODEL_NAME, google_api_key=config.GOOGLE_API_KEY
        )
        self.collection_name = collection_name
        self._ensure_collection_exists()

    def _ensure_collection_exists(self):
        if not self.client.collection_exists(self.collection_name):
            self.client.create_collection(
                collection_name=self.collection_name,
                vectors_config=VectorParams(size=config.VECTOR_SIZE, distance=Distance.COSINE),
            )
            print(f"Collection '{self.collection_name}' created.")
        else:
            print(f"Collection '{self.collection_name}' already exists.")

    def load_documents(self, file_path: str) -> List[Document]:
        loader = PyPDFLoader(file_path, mode="single")
        documents = loader.load()
        print(f"Loaded {len(documents)} documents from {file_path}")
        return documents

    def split_documents(self, documents: List[Document]) -> List[Document]:
        text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=config.CHUNK_SIZE,
            chunk_overlap=config.CHUNK_OVERLAP,
        )
        texts = text_splitter.split_documents(documents)
        print(f"Split into {len(texts)} chunks")
        return texts

    def index_documents(self, texts: List[Document],collection_name: str):
        if not texts:
            print("No texts to index.")
            return

        document_ids = [str(uuid4()) for _ in range(len(texts))]
        
        print("Generating embeddings...")
        document_vectors = self.embedding_model.embed_documents(
            [t.page_content for t in texts]
        )

        print("Upserting points to Qdrant...")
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
        print("Indexing complete.")

    def search(self, query: str, limit: int = 3) -> List[Any]:
        query_vector = self.embedding_model.embed_query(query)
        print(f"Query vector length: {len(query_vector)}")

        search_result = self.client.query_points(
            collection_name=self.collection_name,
            query=query_vector,
            with_payload=True,
            limit=limit,
        ).points
        
        return search_result
