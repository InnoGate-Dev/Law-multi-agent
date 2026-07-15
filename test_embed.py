from dotenv import load_dotenv
load_dotenv()
from config import config
from langchain_google_genai import GoogleGenerativeAIEmbeddings
import socket

old_getaddrinfo = socket.getaddrinfo
def new_getaddrinfo(*args, **kwargs):
    responses = old_getaddrinfo(*args, **kwargs)
    return [response for response in responses if response[0] == socket.AF_INET]
socket.getaddrinfo = new_getaddrinfo

print("Model:", config.EMBEDDING_MODEL_NAME)
embeddings = GoogleGenerativeAIEmbeddings(
    model=config.EMBEDDING_MODEL_NAME,
    google_api_key=config.GOOGLE_API_KEY,
)
vec = embeddings.embed_query("test")
print("Dimension:", len(vec))
