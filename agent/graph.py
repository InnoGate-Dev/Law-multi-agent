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

    prompt = list(messages)
    
    # Log user input
    for i, m in enumerate(prompt):
        if getattr(m, "type", "") == "human" or type(m).__name__ == "HumanMessage":
            logger.info("planner_node() — User Input: %s", getattr(m, "content", ""))

    # We use LLM without bound tools to avoid the planner attempting tool calls
    plan_response = planner_agent.invoke({"messages": prompt})
    final_plan_msg = plan_response["messages"][-1]
    logger.info("planner_node() — plan generated:\n%s", final_plan_msg.content)

    return {"plan": final_plan_msg.content}


def retriever_node(state: AgentState):
    logger.debug("retriever_node() — entry")
    messages = state.get("messages", [])
    prompt = list(messages)
    
    logger.debug("[retriever_node] INPUT PROMPT:")
    for m in prompt:
        logger.debug("  [%s]: %s", getattr(m, 'type', type(m).__name__), getattr(m, 'content', ''))

    response = rectrival_agent.invoke({"messages": prompt})
    
    # Since rectrival_agent is a compiled graph, its output is a state dict with history of messages
    # We yield the new messages added by the sub-agent
    new_messages = response["messages"][len(prompt):]
    logger.info("retriever_node() — response generated, returning %d new message(s)", len(new_messages))
    
    logger.debug("[retriever_node] OUTPUT NEW MESSAGES (%d):", len(new_messages))
    for m in new_messages:
        logger.debug("  [%s]: %s", getattr(m, 'type', type(m).__name__), getattr(m, 'content', ''))
    
    for i, m in enumerate(new_messages):
        # We can log the content of the new messages which typically includes tool calls/outputs
        logger.info("retriever_node() — New Message %d: type=%s, content=%s", i, type(m).__name__, getattr(m, 'content', ''))

    return {"messages": new_messages}

def generator_node(state: AgentState):
    logger.debug("generator_node() — entry")
    messages = state.get("messages", [])
    prompt =  list(messages)
    
    logger.debug("generator_node() — sending %d messages to response_agent", len(prompt))
    for i, m in enumerate(prompt):
        logger.debug("  Message %d: role=%s, type=%s, content_len=%d", i, getattr(m, 'role', 'N/A'), type(m).__name__, len(getattr(m, 'content', '')))

    # invoke using response_agent instead of llm directly
    # since response_agent is also built with create_agent, it returns a dict
    final_response_state = response_agent.invoke({"messages": prompt})
    final_response_msg = final_response_state["messages"][-1]
    logger.info("generator_node() — final response generated:\n%s", getattr(final_response_msg, 'content', ''))

    return {"messages": [final_response_msg]}


def generator_node_reasonor(state: AgentState):
    """Pro-plan generator with reasoning (deepseek-reasoner). Used only when
    the user explicitly enables the reasoning toggle — pro-only feature."""
    logger.debug("generator_node_reasonor() — entry")
    messages = state.get("messages", [])
    prompt =  list(messages)
    
    logger.debug("generator_node_reasonor() — sending %d messages to response_agent_reasonor", len(prompt))
    for i, m in enumerate(prompt):
        logger.debug("  Message %d: role=%s, type=%s, content_len=%d", i, getattr(m, 'role', 'N/A'), type(m).__name__, len(getattr(m, 'content', '')))

    final_response_state = response_agent_reasonor.invoke({"messages": prompt})
    final_response_msg = final_response_state["messages"][-1]
    
    logger.info("generator_node_reasonor() — final response generated:\n%s", getattr(final_response_msg, 'content', ''))

    return {"messages": [final_response_msg]}


def generator_node_pro(state: AgentState):
    """Pro-plan generator without reasoning (deepseek_pro_llm). Used for pro
    users when the reasoning toggle is OFF — higher token ceiling, same chat model."""
    logger.debug("generator_node_pro() — entry")
    messages = state.get("messages", [])
    prompt = list(messages)

    logger.debug("generator_node_pro() — sending %d messages to pro_response_agent", len(prompt))
    for i, m in enumerate(prompt):
        logger.debug("  Message %d: role=%s, type=%s, content_len=%d", i, getattr(m, 'role', 'N/A'), type(m).__name__, len(getattr(m, 'content', '')))

    final_response_state = pro_response_agent.invoke({"messages": prompt})
    final_response_msg = final_response_state["messages"][-1]

    logger.info("generator_node_pro() — final response generated:\n%s", getattr(final_response_msg, 'content', ''))

    return {"messages": [final_response_msg]}
    


def buildStanderdGraph():
    # Build the LangGraph
    stdworkflow = StateGraph(AgentState)

    stdworkflow.add_node("planner", planner_node)
    stdworkflow.add_node("retriever", retriever_node)
    stdworkflow.add_node("generator", generator_node)

    # Connect the nodes
    stdworkflow.add_edge(START, "planner")
    stdworkflow.add_edge("planner", "retriever")
    # Direct edge from retriever to generator as tools are evaluated inside the retriever sub-agent
    stdworkflow.add_edge("retriever", "generator")
    stdworkflow.add_edge("generator", END)

    # Compile the graph
    # memory = MemorySaver()
    # supervisor_agent = workflow.compile(checkpointer=memory)
    return stdworkflow.compile(checkpointer=MemorySaver())

def _pro_planner_node(state: AgentState):
    """Pro-plan planner node — uses deepseek_pro_llm (higher token ceiling)."""
    logger.debug("_pro_planner_node() — entry")
    messages = state.get("messages", [])
    prompt = list(messages)
    
    # Log user input
    for i, m in enumerate(prompt):
        if getattr(m, "type", "") == "human" or type(m).__name__ == "HumanMessage":
            logger.info("_pro_planner_node() — User Input: %s", getattr(m, "content", ""))

    plan_response = pro_planner_agent.invoke({"messages": prompt})
    final_plan_msg = plan_response["messages"][-1]
    logger.info("_pro_planner_node() — plan generated:\n%s", final_plan_msg.content)

    return {"plan": final_plan_msg.content}


def _pro_retriever_node(state: AgentState):
    """Pro-plan retriever node — uses deepseek_pro_llm (higher token ceiling)."""
    logger.debug("_pro_retriever_node() — entry")
    messages = state.get("messages", [])
    prompt = list(messages)
    
    logger.debug("🔍 [_pro_retriever_node] INPUT PROMPT:")
    for m in prompt:
        logger.debug("  [%s]: %s", getattr(m, 'type', type(m).__name__), getattr(m, 'content', ''))

    response = pro_rectrival_agent.invoke({"messages": prompt})
    new_messages = response["messages"][len(prompt):]
    logger.info("_pro_retriever_node() — response generated, returning %d new message(s)", len(new_messages))
    
    logger.debug("✅ [_pro_retriever_node] OUTPUT NEW MESSAGES (%d):", len(new_messages))
    for m in new_messages:
        logger.debug("  [%s]: %s", getattr(m, 'type', type(m).__name__), getattr(m, 'content', ''))

    for i, m in enumerate(new_messages):
        # We can log the content of the new messages which typically includes tool calls/outputs
        logger.info("_pro_retriever_node() — New Message %d: type=%s, content=%s", i, type(m).__name__, getattr(m, 'content', ''))

    return {"messages": new_messages}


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
