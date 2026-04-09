import os
import sys

# Add the project root to sys.path to allow importing sibling modules like 'core', 'tool', etc.
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import operator
from typing import Annotated, Sequence, TypedDict, Literal

from langchain_core.messages import BaseMessage, SystemMessage, HumanMessage, AIMessage
from langgraph.graph import START, END, StateGraph
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode
from langgraph.checkpoint.memory import MemorySaver

from core import llm
from core.logger import get_logger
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

tool_node = ToolNode(tools)

class AgentState(TypedDict):
    messages: Annotated[Sequence[BaseMessage], add_messages]
    plan: str


def planner_node(state: AgentState):
    logger.debug("planner_node() — entry")
    messages = state.get("messages", [])

    prompt = [SystemMessage(content=PLANNER_AGENT_PROMPT)] + list(messages)

    # We use LLM without bound tools to avoid the planner attempting tool calls
    plan_response = llm.invoke(prompt)
    logger.debug("planner_node() — plan generated (%d chars)", len(plan_response.content))

    return {"plan": plan_response.content}


def retriever_node(state: AgentState):
    logger.debug("retriever_node() — entry")
    messages = state.get("messages", [])
    plan = state.get("plan", "")

    # Bind tools to enable the LLM to call them
    llm_with_tools = llm.bind_tools(tools)

    system_prompt = f"{RETRIEVAL_AGENT_PROMPT}\n\n<EXECUTION_PLAN>\n{plan}\n</EXECUTION_PLAN>"
    prompt = [SystemMessage(content=system_prompt)] + list(messages)

    response = llm_with_tools.invoke(prompt)
    tool_calls = getattr(response, "tool_calls", [])
    logger.debug("retriever_node() — response contains %d tool call(s)", len(tool_calls))

    return {"messages": [response]}


def should_continue_retrieval(state: AgentState) -> Literal["tools", "generator"]:
    messages = state.get("messages", [])
    last_message = messages[-1]

    # If there are tool calls, route to the tools node
    if hasattr(last_message, 'tool_calls') and last_message.tool_calls:
        logger.info("Routing to tools (%d tool call(s) detected)", len(last_message.tool_calls))
        return "tools"
    # Otherwise, retrieval is complete, move to generator
    logger.info("Retrieval complete — routing to generator")
    return "generator"


def generator_node(state: AgentState):
    logger.debug("generator_node() — entry")
    messages = state.get("messages", [])

    plan = state.get("plan", "")
    system_prompt = f"{ANSWER_AGENT_PROMPT}\n\n<EXECUTION_PLAN>\n{plan}\n</EXECUTION_PLAN>"
    prompt = [SystemMessage(content=system_prompt)] + list(messages)

    final_response = llm.invoke(prompt)
    logger.info("generator_node() — final response generated (%d chars)", len(final_response.content))

    return {"messages": [final_response]}


# Build the LangGraph
workflow = StateGraph(AgentState)

workflow.add_node("planner", planner_node)
workflow.add_node("retriever", retriever_node)
workflow.add_node("tools", tool_node)
workflow.add_node("generator", generator_node)

# Connect the nodes
workflow.add_edge(START, "planner")
workflow.add_edge("planner", "retriever")
workflow.add_conditional_edges("retriever", should_continue_retrieval)
workflow.add_edge("tools", "retriever")
workflow.add_edge("generator", END)

# Compile the graph
memory = MemorySaver()
supervisor_agent = workflow.compile(checkpointer=memory)

logger.info("LangGraph supervisor agent compiled successfully.")