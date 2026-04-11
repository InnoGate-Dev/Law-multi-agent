import getpass
import os
import sys

# Add the project root to sys.path to allow importing sibling modules like 'config'
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from langchain_deepseek import ChatDeepSeek
from config import GOOGLE_API_KEY, MODEL_NAME, DEEPSEEK_API_KEY
from core.logger import get_logger

logger = get_logger(__name__)

if "DEEPSEEK_API_KEY" not in os.environ:
    os.environ["DEEPSEEK_API_KEY"] = getpass.getpass("Enter your DeepSeek API key: ")


deepseek_llm = ChatDeepSeek(
    model="deepseek-chat",
    temperature=0,
    max_tokens=None,
    timeout=None,
    max_retries=2,
    api_key=DEEPSEEK_API_KEY,
    # other params...
)

deepseek_reasonor = ChatDeepSeek(
    model="deepseek-reasoner",
    temperature=0,
    max_tokens=None,
    timeout=None,
    max_retries=2,
    api_key=DEEPSEEK_API_KEY,
    # other params...
)

logger.info("ChatDeepSeek initialised (model=%s)", MODEL_NAME)


