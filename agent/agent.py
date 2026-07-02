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
    retrieve_from_evidence_law,
)

from core.logger import get_logger
from core.llm import deepseek_llm, deepseek_pro_llm, deepseek_reasonor, deepseek_llm_for_rectrival
from core.exceptions import AgentInitialisationError

from prompt import PLANNER_AGENT_PROMPT, RETRIEVAL_AGENT_PROMPT, ANSWER_AGENT_PROMPT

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
    retrieve_from_evidence_law,
]


def _create_agent_safe(llm, label: str, tools=None, system_prompt=None):
    """Wrap create_agent() with error handling and logging.

    Raises:
        AgentInitialisationError: If the agent cannot be created.
    """
    kwargs = {"system_prompt": system_prompt} if system_prompt else {}
    if tools is not None:
        kwargs["tools"] = tools
    try:
        agent = create_agent(llm, **kwargs)
        logger.debug("Agent '%s' created successfully.", label)
        return agent
    except Exception as exc:
        logger.error(
            "Failed to create agent '%s': %s", label, exc, exc_info=True
        )
        raise AgentInitialisationError(
            f"Cannot create agent '{label}': {exc}"
        ) from exc


# ── Standard plan agents (deepseek-chat, free-tier token limits) ──────────────
planner_agent    = _create_agent_safe(deepseek_llm,               label="std-planner",  system_prompt=PLANNER_AGENT_PROMPT)
rectrival_agent  = _create_agent_safe(deepseek_llm_for_rectrival,  label="std-retrieval", tools=tools, system_prompt=RETRIEVAL_AGENT_PROMPT)
response_agent   = _create_agent_safe(deepseek_llm,               label="std-generator", system_prompt=ANSWER_AGENT_PROMPT)

# ── Pro plan agents (deepseek-chat, pro-tier token limits) ────────────────────
pro_planner_agent   = _create_agent_safe(deepseek_pro_llm,             label="pro-planner",  system_prompt=PLANNER_AGENT_PROMPT)
pro_rectrival_agent = _create_agent_safe(deepseek_llm_for_rectrival,   label="pro-retrieval", tools=tools, system_prompt=RETRIEVAL_AGENT_PROMPT)
# Standard pro generator — used when reasoning toggle is OFF
pro_response_agent  = _create_agent_safe(deepseek_pro_llm,             label="pro-generator", system_prompt=ANSWER_AGENT_PROMPT)

# ── Pro plan — Reasoning response agent (deepseek-reasoner, pro-only) ─────────
# Only instantiated and used when the user explicitly enables the reasoning toggle.
response_agent_reasonor = _create_agent_safe(deepseek_reasonor, label="pro-reasoner-generator", system_prompt=ANSWER_AGENT_PROMPT)

logger.info("All agents initiated successfully (std + pro + pro-reasoning).")