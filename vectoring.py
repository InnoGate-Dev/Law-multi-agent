from typing import List, Dict, Any, Optional
from uuid import uuid4
from langchain_community.document_loaders import PyPDFLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_openai import OpenAIEmbeddings
from langchain_core.documents import Document
from qdrant_client import QdrantClient
from qdrant_client.models import PointStruct, VectorParams, Distance
# from sentence_transformers import SentenceTransformer
from config import config

class VectorStore:
    def __init__(self):
        self.client = QdrantClient(config.QDRANT_URL)
        self.embedding_model =OpenAIEmbeddings(model="text-embedding-3-small",api_key=config.OPEN_AI_API_KEY) #SentenceTransformer(config.EMBEDDING_MODEL_NAME, device=config.DEVICE)
        self._ensure_collection_exists()

    def _ensure_collection_exists(self):
        if not self.client.collection_exists(config.COLLECTION_NAME):
            self.client.create_collection(
                collection_name=config.COLLECTION_NAME,
                vectors_config=VectorParams(size=config.VECTOR_SIZE, distance=Distance.COSINE),
            )
            print(f"Collection '{config.COLLECTION_NAME}' created.")
        else:
            print(f"Collection '{config.COLLECTION_NAME}' already exists.")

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

    def index_documents(self, texts: List[Document]):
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
            collection_name=config.COLLECTION_NAME,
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
            collection_name=config.COLLECTION_NAME,
            query=query_vector,
            with_payload=True,
            limit=limit,
        ).points
        
        return search_result
