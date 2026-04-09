import os
import sys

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

from agent.agent import planner_agent, rectrival_agent, response_agent

logger = get_logger(__name__)



class AgentState(TypedDict):
    messages: Annotated[Sequence[BaseMessage], add_messages]
    plan: str


def planner_node(state: AgentState):
    logger.debug("planner_node() — entry")
    messages = state.get("messages", [])

    prompt = list(messages)

    # We use LLM without bound tools to avoid the planner attempting tool calls
    plan_response = planner_agent.invoke(prompt)
    logger.debug("planner_node() — plan generated (%d chars)", len(plan_response.content))

    return {"plan": plan_response.content}


def retriever_node(state: AgentState):
    logger.debug("retriever_node() — entry")
    messages = state.get("messages", [])

    prompt = list(messages)

    response = rectrival_agent.invoke(prompt)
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
    print("Final responce ======>")
    print(final_response)
    logger.info("generator_node() — final response generated (%d chars)", len(final_response.content))

    return {"messages": [final_response]}


# Build the LangGraph
workflow = StateGraph(AgentState)

workflow.add_node("planner", planner_node)
workflow.add_node("retriever", retriever_node)
workflow.add_node("generator", generator_node)

# Connect the nodes
workflow.add_edge(START, "planner")
workflow.add_edge("planner", "retriever")
workflow.add_conditional_edges("retriever", should_continue_retrieval)
workflow.add_edge("generator", END)

# Compile the graph
memory = MemorySaver()
supervisor_agent = workflow.compile(checkpointer=memory)
