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

for model_name in ["models/embedding-001", "models/text-embedding-004"]:
    try:
        embeddings = GoogleGenerativeAIEmbeddings(
            model=model_name,
            google_api_key=config.GOOGLE_API_KEY,
        )
        vec = embeddings.embed_query("test")
        print(f"{model_name}: {len(vec)}")
    except Exception as e:
        print(f"{model_name}: {e}")
