import os
import sys

# Add the project root to sys.path to allow importing sibling modules like 'core', 'tool', etc.
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from langchain.agents import create_agent
from tool.rectrive_data import (
    retrieve_from_civil_law,
    retrieve_from_roman_dutch_law,
    retrieve_from_penal_code,
    retrieve_from_thesawalamai_law,
    retrieve_from_muslim_law,
    retrieve_from_kandyan_law,
    retrieve_from_criminal_law,
    retrieve_from_constitution,
    retrieve_from_evidence_law
)

from core.logger import get_logger
from core.llm import deepseek_llm, deepseek_pro_llm, deepseek_reasonor, deepseek_llm_for_rectrival

from prompt import (
    PLANNER_AGENT_PROMPT,
    RETRIEVAL_AGENT_PROMPT,
    ANSWER_AGENT_PROMPT_STD,
    ANSWER_AGENT_PROMPT_PRO,
    ANSWER_AGENT_PROMPT_REASONING,
)

logger = get_logger(__name__)

tools = [
    retrieve_from_civil_law,
    retrieve_from_roman_dutch_law,
    retrieve_from_penal_code,
    retrieve_from_thesawalamai_law,
    retrieve_from_muslim_law,
    retrieve_from_kandyan_law,
    retrieve_from_criminal_law,
    retrieve_from_constitution,
    retrieve_from_evidence_law
]

# ── Standard plan agents (deepseek-chat, free-tier token limits) ──────────────
planner_agent = create_agent(deepseek_llm, system_prompt=PLANNER_AGENT_PROMPT)
rectrival_agent = create_agent(deepseek_llm_for_rectrival, tools=tools, system_prompt=RETRIEVAL_AGENT_PROMPT)
response_agent = create_agent(deepseek_llm, system_prompt=ANSWER_AGENT_PROMPT_STD)

# ── Pro plan agents (deepseek-chat, pro-tier token limits) ────────────────────
pro_planner_agent   = create_agent(deepseek_pro_llm, system_prompt=PLANNER_AGENT_PROMPT)
pro_rectrival_agent = create_agent(deepseek_llm_for_rectrival, tools=tools, system_prompt=RETRIEVAL_AGENT_PROMPT)
# Standard pro generator — used when reasoning toggle is OFF
pro_response_agent  = create_agent(deepseek_pro_llm, system_prompt=ANSWER_AGENT_PROMPT_PRO)

# ── Pro plan — Reasoning response agent (deepseek-reasoner, pro-only) ─────────
# Only instantiated and used when the user explicitly enables the reasoning toggle.
response_agent_reasonor = create_agent(deepseek_reasonor, system_prompt=ANSWER_AGENT_PROMPT_REASONING)

logger.info("Agents initiated successfully (std + pro + pro-reasoning).")