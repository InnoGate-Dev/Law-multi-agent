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
from prompt import ANSWER_AGENT_PROMPT

logger = get_logger(__name__)



class AgentState(TypedDict):
    messages: Annotated[Sequence[BaseMessage], add_messages]
    plan: str


def planner_node(state: AgentState):
    logger.debug("planner_node() — entry")
    messages = state.get("messages", [])

    prompt = list(messages)

    # We use LLM without bound tools to avoid the planner attempting tool calls
    plan_response = planner_agent.invoke({"messages": prompt})
    final_plan_msg = plan_response["messages"][-1]
    
    logger.debug("planner_node() — plan generated (%d chars)", len(final_plan_msg.content))

    return {"plan": final_plan_msg.content}


def retriever_node(state: AgentState):
    logger.debug("retriever_node() — entry")
    messages = state.get("messages", [])

    prompt = list(messages)

    response = rectrival_agent.invoke({"messages": prompt})
    # Since rectrival_agent is a compiled graph, its output is a state dict with history of messages
    # We yield the new messages added by the sub-agent
    new_messages = response["messages"][len(prompt):]
    logger.debug("retriever_node() — response generated, returning %d new message(s)", len(new_messages))

    return {"messages": new_messages}


# Removed should_continue_retrieval since sub-agent handles tools natively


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
    
    logger.info("generator_node() — final response generated (%d chars)", len(getattr(final_response_msg, 'content', '')))

    return {"messages": [final_response_msg]}


# Build the LangGraph
workflow = StateGraph(AgentState)

workflow.add_node("planner", planner_node)
workflow.add_node("retriever", retriever_node)
workflow.add_node("generator", generator_node)

# Connect the nodes
workflow.add_edge(START, "planner")
workflow.add_edge("planner", "retriever")
# Direct edge from retriever to generator as tools are evaluated inside the retriever sub-agent
workflow.add_edge("retriever", "generator")
workflow.add_edge("generator", END)

# Compile the graph
memory = MemorySaver()
supervisor_agent = workflow.compile(checkpointer=memory)
