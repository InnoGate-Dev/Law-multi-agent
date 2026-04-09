import getpass
import os
import sys

# Add the project root to sys.path to allow importing sibling modules like 'config'
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from langchain_google_genai import ChatGoogleGenerativeAI

from config import GOOGLE_API_KEY, MODEL_NAME
from core.logger import get_logger

logger = get_logger(__name__)

if "GOOGLE_API_KEY" not in os.environ:
    os.environ["GOOGLE_API_KEY"] = getpass.getpass("Enter your Google AI API key: ")


llm = ChatGoogleGenerativeAI(
    model=MODEL_NAME,
    temperature=1.0,  # Gemini 3.0+ defaults to 1.0
    max_tokens=None,
    timeout=None,
    max_retries=2,
    api_key=GOOGLE_API_KEY,
    # other params...
)

logger.info("ChatGoogleGenerativeAI initialised (model=%s)", MODEL_NAME)


