import os
import sys

# Add the project root to sys.path to allow importing sibling modules like 'core', 'tool', etc.
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from langchain.agents import create_agent
from core.llm import llm
from tool.rectrive_data import (
    retrieve_from_civil_law,
    retrieve_from_roman_dutch_law,
    retrieve_from_penal_code,
    retrieve_from_thesawalamai_law,
    retrieve_from_muslim_law,
    retrieve_from_kandyan_law,
    retrieve_from_english_law,
    retrieve_from_criminal_law,
    retrieve_from_constitution
)

from core.logger import get_logger


from prompt import PLANNER_AGENT_PROMPT, RETRIEVAL_AGENT_PROMPT, ANSWER_AGENT_PROMPT

logger = get_logger(__name__)

tools = [
    retrieve_from_civil_law,
    retrieve_from_roman_dutch_law,
    retrieve_from_penal_code,
    retrieve_from_thesawalamai_law,
    retrieve_from_muslim_law,
    retrieve_from_kandyan_law,
    retrieve_from_english_law,
    retrieve_from_criminal_law,
    retrieve_from_constitution
]

planner_agent = create_agent(llm, system_prompt=PLANNER_AGENT_PROMPT)
rectrival_agent = create_agent(llm, tools=tools, system_prompt=RETRIEVAL_AGENT_PROMPT)
response_agent = create_agent(llm, system_prompt=ANSWER_AGENT_PROMPT)

logger.info("Agents initated successfully.")