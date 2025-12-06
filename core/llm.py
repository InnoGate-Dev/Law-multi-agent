from langchain_openai import ChatOpenAI
from config.config import MODEL_NAME,OPEN_AI_API_KEY

llm = ChatOpenAI(model=MODEL_NAME, api_key=OPEN_AI_API_KEY)
