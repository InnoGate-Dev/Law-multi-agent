import os
import sys
import time

# Add the project root to sys.path to allow importing sibling modules like 'core', 'tool', etc.
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import operator
from typing import Annotated, Sequence, TypedDict, Literal

from langchain_core.messages import BaseMessage, SystemMessage, HumanMessage, AIMessage
from langgraph.graph import START, END, StateGraph
from langgraph.graph.message import add_messages
from langgraph.checkpoint.memory import MemorySaver

from core import llm
from core.logger import get_logger
from core.exceptions import AgentError, AgentInitialisationError
from response.answer_responce_model import AnswerOutput

from agent.agent import (
    planner_agent, rectrival_agent, response_agent,
    pro_planner_agent, pro_rectrival_agent, pro_response_agent, response_agent_reasonor,
)
from prompt import ANSWER_AGENT_PROMPT

logger = get_logger(__name__)


class AgentState(TypedDict):
    messages: Annotated[Sequence[BaseMessage], add_messages]
    plan: str


# ── Node functions ────────────────────────────────────────────────────────────

def planner_node(state: AgentState) -> dict:
    """Standard planner node — builds a retrieval plan from the user message."""
    logger.debug("planner_node() — entry")
    messages = state.get("messages", [])
    t0 = time.monotonic()
    try:
        plan_response = planner_agent.invoke({"messages": list(messages)})
        final_plan_msg = plan_response["messages"][-1]
        elapsed_ms = (time.monotonic() - t0) * 1000
        logger.debug(
            "planner_node() — plan generated (chars=%d, elapsed=%.1fms)",
            len(final_plan_msg.content), elapsed_ms,
        )
        return {"plan": final_plan_msg.content}
    except Exception as exc:
        elapsed_ms = (time.monotonic() - t0) * 1000
        logger.error(
            "planner_node() FAILED after %.1fms — exception_type=%s: %s",
            elapsed_ms, type(exc).__name__, exc, exc_info=True,
        )
        raise AgentError(f"Planner node error: {exc}") from exc


def retriever_node(state: AgentState) -> dict:
    """Standard retriever node — calls law retrieval tools."""
    logger.debug("retriever_node() — entry")
    messages = state.get("messages", [])
    prompt = list(messages)
    t0 = time.monotonic()
    try:
        response = rectrival_agent.invoke({"messages": prompt})
        new_messages = response["messages"][len(prompt):]
        elapsed_ms = (time.monotonic() - t0) * 1000
        logger.debug(
            "retriever_node() — done (new_messages=%d, elapsed=%.1fms)",
            len(new_messages), elapsed_ms,
        )
        return {"messages": new_messages}
    except Exception as exc:
        elapsed_ms = (time.monotonic() - t0) * 1000
        logger.error(
            "retriever_node() FAILED after %.1fms — exception_type=%s: %s",
            elapsed_ms, type(exc).__name__, exc, exc_info=True,
        )
        raise AgentError(f"Retriever node error: {exc}") from exc


def _finalise_generator_output(label: str, result: dict, elapsed_ms: float) -> dict:
    """
    Shared post-processing for every generator node:
    - Validates the AnswerOutput is present and non-empty.
    - Converts it to a JSON AIMessage.
    - Emits a standardised INFO log so all generator paths are comparable.
    """
    answer_output: AnswerOutput = result["messages"][-1]

    if not isinstance(answer_output, AnswerOutput):
        logger.error(
            "%s returned unexpected type %s instead of AnswerOutput.",
            label, type(answer_output).__name__,
        )
        raise AgentError(
            f"{label}: agent returned {type(answer_output).__name__}, expected AnswerOutput"
        )

    full_answer_len = len(answer_output.full_answer or "")
    json_content = answer_output.model_dump_json()
    json_len = len(json_content)

    if not answer_output.full_answer:
        logger.warning(
            "%s produced an EMPTY full_answer "
            "(confidence=%s, sub_answers=%d, elapsed=%.1fms). "
            "AIMessage will contain a placeholder.",
            label,
            answer_output.answer_confidence_overall,
            len(answer_output.sub_answers),
            elapsed_ms,
        )
    else:
        logger.info(
            "%s OK — confidence=%s, sub_answers=%d, "
            "full_answer_len=%d, json_len=%d, elapsed=%.1fms",
            label,
            answer_output.answer_confidence_overall,
            len(answer_output.sub_answers),
            full_answer_len,
            json_len,
            elapsed_ms,
        )

    ai_message = AIMessage(content=json_content)
    logger.debug(
        "%s AIMessage.content set (json_len=%d, first_100=%r)",
        label, json_len, json_content[:100],
    )
    return {"messages": [ai_message]}


def generator_node(state: AgentState) -> dict:
    """Standard generator node — synthesises the final AnswerOutput."""
    label = "generator_node[std]"
    logger.debug("%s — entry", label)
    t0 = time.monotonic()
    try:
        result = response_agent({"messages": state.get("messages", [])})
        elapsed_ms = (time.monotonic() - t0) * 1000
        return _finalise_generator_output(label, result, elapsed_ms)
    except AgentError:
        raise
    except Exception as exc:
        elapsed_ms = (time.monotonic() - t0) * 1000
        logger.error(
            "%s FAILED after %.1fms — exception_type=%s: %s",
            label, elapsed_ms, type(exc).__name__, exc, exc_info=True,
        )
        raise AgentError(f"Generator node error: {exc}") from exc


def generator_node_reasonor(state: AgentState) -> dict:
    """Pro-plan generator with reasoning (deepseek-reasoner).
    Used only when the user explicitly enables the reasoning toggle — pro-only feature."""
    label = "generator_node[pro-reasoner]"
    logger.debug("%s — entry", label)
    t0 = time.monotonic()
    try:
        result = response_agent_reasonor({"messages": state.get("messages", [])})
        elapsed_ms = (time.monotonic() - t0) * 1000
        return _finalise_generator_output(label, result, elapsed_ms)
    except AgentError:
        raise
    except Exception as exc:
        elapsed_ms = (time.monotonic() - t0) * 1000
        logger.error(
            "%s FAILED after %.1fms — exception_type=%s: %s",
            label, elapsed_ms, type(exc).__name__, exc, exc_info=True,
        )
        raise AgentError(f"Reasoner generator node error: {exc}") from exc


def generator_node_pro(state: AgentState) -> dict:
    """Pro-plan generator without reasoning (deepseek_pro_llm).
    Used for pro users when the reasoning toggle is OFF — higher token ceiling, same chat model."""
    label = "generator_node[pro]"
    logger.debug("%s — entry", label)
    t0 = time.monotonic()
    try:
        result = pro_response_agent({"messages": state.get("messages", [])})
        elapsed_ms = (time.monotonic() - t0) * 1000
        return _finalise_generator_output(label, result, elapsed_ms)
    except AgentError:
        raise
    except Exception as exc:
        elapsed_ms = (time.monotonic() - t0) * 1000
        logger.error(
            "%s FAILED after %.1fms — exception_type=%s: %s",
            label, elapsed_ms, type(exc).__name__, exc, exc_info=True,
        )
        raise AgentError(f"Pro generator node error: {exc}") from exc


# ── Pro plan planner / retriever nodes ────────────────────────────────────────

def _pro_planner_node(state: AgentState) -> dict:
    """Pro-plan planner node — uses deepseek_pro_llm (higher token ceiling)."""
    logger.debug("_pro_planner_node() — entry")
    messages = state.get("messages", [])
    t0 = time.monotonic()
    try:
        plan_response = pro_planner_agent.invoke({"messages": list(messages)})
        final_plan_msg = plan_response["messages"][-1]
        elapsed_ms = (time.monotonic() - t0) * 1000
        logger.debug(
            "_pro_planner_node() — plan generated (chars=%d, elapsed=%.1fms)",
            len(final_plan_msg.content), elapsed_ms,
        )
        return {"plan": final_plan_msg.content}
    except Exception as exc:
        elapsed_ms = (time.monotonic() - t0) * 1000
        logger.error(
            "_pro_planner_node() FAILED after %.1fms — exception_type=%s: %s",
            elapsed_ms, type(exc).__name__, exc, exc_info=True,
        )
        raise AgentError(f"Pro planner node error: {exc}") from exc


def _pro_retriever_node(state: AgentState) -> dict:
    """Pro-plan retriever node — uses deepseek_pro_llm (higher token ceiling)."""
    logger.debug("_pro_retriever_node() — entry")
    messages = state.get("messages", [])
    prompt = list(messages)
    t0 = time.monotonic()
    try:
        response = pro_rectrival_agent.invoke({"messages": prompt})
        new_messages = response["messages"][len(prompt):]
        elapsed_ms = (time.monotonic() - t0) * 1000
        logger.debug(
            "_pro_retriever_node() — done (new_messages=%d, elapsed=%.1fms)",
            len(new_messages), elapsed_ms,
        )
        return {"messages": new_messages}
    except Exception as exc:
        elapsed_ms = (time.monotonic() - t0) * 1000
        logger.error(
            "_pro_retriever_node() FAILED after %.1fms — exception_type=%s: %s",
            elapsed_ms, type(exc).__name__, exc, exc_info=True,
        )
        raise AgentError(f"Pro retriever node error: {exc}") from exc


# ── Graph builders ────────────────────────────────────────────────────────────

def buildStanderdGraph():
    """Build and compile the standard (free-tier) LangGraph workflow."""
    try:
        stdworkflow = StateGraph(AgentState)
        stdworkflow.add_node("planner",   planner_node)
        stdworkflow.add_node("retriever", retriever_node)
        stdworkflow.add_node("generator", generator_node)
        stdworkflow.add_edge(START, "planner")
        stdworkflow.add_edge("planner",   "retriever")
        stdworkflow.add_edge("retriever", "generator")
        stdworkflow.add_edge("generator", END)
        graph = stdworkflow.compile(checkpointer=MemorySaver())
        logger.info("Standard graph compiled successfully.")
        return graph
    except Exception as exc:
        logger.error("Failed to compile standard graph: %s", exc, exc_info=True)
        raise AgentInitialisationError(f"Cannot compile standard graph: {exc}") from exc


def buildProGraph():
    """Pro-plan workflow (reasoning OFF): all nodes use pro-tier token limits
    but keep the standard deepseek-chat model — faster and cheaper than the reasoner."""
    try:
        proworkflow = StateGraph(AgentState)
        proworkflow.add_node("planner",   _pro_planner_node)
        proworkflow.add_node("retriever", _pro_retriever_node)
        proworkflow.add_node("generator", generator_node_pro)
        proworkflow.add_edge(START, "planner")
        proworkflow.add_edge("planner",   "retriever")
        proworkflow.add_edge("retriever", "generator")
        proworkflow.add_edge("generator", END)
        graph = proworkflow.compile(checkpointer=MemorySaver())
        logger.info("Pro graph compiled successfully.")
        return graph
    except Exception as exc:
        logger.error("Failed to compile pro graph: %s", exc, exc_info=True)
        raise AgentInitialisationError(f"Cannot compile pro graph: {exc}") from exc


def buildReasonerGraph():
    """Pro-plan workflow with reasoning ON: the generator uses deepseek-reasoner.
    Only activated when the user explicitly enables the reasoning toggle."""
    try:
        proworkflow = StateGraph(AgentState)
        proworkflow.add_node("planner",   _pro_planner_node)
        proworkflow.add_node("retriever", _pro_retriever_node)
        proworkflow.add_node("generator", generator_node_reasonor)
        proworkflow.add_edge(START, "planner")
        proworkflow.add_edge("planner",   "retriever")
        proworkflow.add_edge("retriever", "generator")
        proworkflow.add_edge("generator", END)
        graph = proworkflow.compile(checkpointer=MemorySaver())
        logger.info("Reasoner graph compiled successfully.")
        return graph
    except Exception as exc:
        logger.error("Failed to compile reasoner graph: %s", exc, exc_info=True)
        raise AgentInitialisationError(f"Cannot compile reasoner graph: {exc}") from exc


# ── Instantiate the three graphs ──────────────────────────────────────────────
std_agent          = buildStanderdGraph()   # Free / standard plan
pro_agent          = buildProGraph()         # Pro plan, reasoning OFF
pro_reasoner_agent = buildReasonerGraph()    # Pro plan, reasoning ON
