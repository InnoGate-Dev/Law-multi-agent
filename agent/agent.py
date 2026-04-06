"""
Multi-Agent System for Sri Lankan Law AI Assistant

This module defines specialized agents for different legal domains and a supervisor
agent that routes queries to the appropriate specialized agents using LangGraph.
"""

from typing import Annotated, Literal
from typing_extensions import TypedDict

from langchain_core.messages import HumanMessage
from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import add_messages
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.prebuilt import create_react_agent

from core.llm import llm
from prompt import (
    CIVIL_LAW_PROMPT,
    CONSTITUTION_SYSTEM_PROMPT,
    CRIMINAL_LAW_SYSTEM_PROMPT,
    ENGLISH_LAW_SYSTEM_PROMPT,
    KANDYAN_LAW_PROMPT,
    MUSLIM_LAW_PROMPT,
    ROMAN_DUTCH_SYSTEM_PROMPT,
    SUPERVISOR_PROMPT,
    THESAWALAMAI_PROMPT,
    PENAL_CODE_SYSTEM_PROMPT,
)
from tool.constitution import retrieve_from_constitution
from tool.civil_law import retrieve_from_civil_law
from tool.criminal_law import retrieve_from_criminal_law
from tool.english_law import retrieve_from_english_law
from tool.roman_law import retrieve_from_roman_dutch_law
from tool.kandyan_law import retrieve_from_kandyan_law
from tool.thesawalamai_law import retrieve_from_thesawalamai_law
from tool.muslim_law import retrieve_from_muslim_law
from tool.penal_code import retrieve_from_penal_code


# Define tools for each specialized agent
constitution_tools = [retrieve_from_constitution]
civil_tools = [retrieve_from_civil_law]
criminal_tools = [retrieve_from_criminal_law]
english_tools = [retrieve_from_english_law]
roman_dutch_tools = [retrieve_from_roman_dutch_law]
kandyan_tools = [retrieve_from_kandyan_law]
thesawalamai_tools = [retrieve_from_thesawalamai_law]
muslim_tools = [retrieve_from_muslim_law]
penal_code_tools = [retrieve_from_penal_code]


# Create checkpointers for each agent
constitution_checkpointer = InMemorySaver()
civil_checkpointer = InMemorySaver()
english_checkpointer = InMemorySaver()
criminal_checkpointer = InMemorySaver()
kandy_checkpointer = InMemorySaver()
roman_checkpointer = InMemorySaver()
thesawalame_checkpointer = InMemorySaver()
muslim_checkpointer = InMemorySaver()
penal_code_checkpointer = InMemorySaver()


# Create specialized agents using create_react_agent
constitution_agent = create_react_agent(
    llm,
    constitution_tools,
    prompt=CONSTITUTION_SYSTEM_PROMPT,
)

civil_agent = create_react_agent(
    llm,
    civil_tools,
    prompt=CIVIL_LAW_PROMPT,
)

criminal_agent = create_react_agent(
    llm,
    criminal_tools,
    prompt=CRIMINAL_LAW_SYSTEM_PROMPT,
)

english_agent = create_react_agent(
    llm,
    english_tools,
    prompt=ENGLISH_LAW_SYSTEM_PROMPT,
)

kandyan_agent = create_react_agent(
    llm,
    kandyan_tools,
    prompt=KANDYAN_LAW_PROMPT,
)

roman_dutch_agent = create_react_agent(
    llm,
    roman_dutch_tools,
    prompt=ROMAN_DUTCH_SYSTEM_PROMPT,
)

thesawalamai_agent = create_react_agent(
    llm,
    thesawalamai_tools,
    prompt=THESAWALAMAI_PROMPT,
)

muslim_agent = create_react_agent(
    llm,
    muslim_tools,
    prompt=MUSLIM_LAW_PROMPT,
)

penal_code_agent = create_react_agent(
    llm,
    penal_code_tools,
    prompt=PENAL_CODE_SYSTEM_PROMPT,
)


# Define state for supervisor
class SupervisorState(TypedDict):
    """State for the supervisor agent system."""
    messages: Annotated[list, add_messages]
    next: str


# Define agent names for routing
members = [
    "constitution_agent",
    "civil_agent", 
    "criminal_agent",
    "english_agent",
    "kandyan_agent",
    "roman_dutch_agent",
    "thesawalamai_agent",
    "muslim_agent",
    "penal_code_agent",
]

# System prompt for supervisor routing
system_prompt = (
    f"{SUPERVISOR_PROMPT}\n\n"
    "Given the conversation above, who should act next? "
    "Or should we FINISH? Select one of: {members}, or FINISH."
).format(members=str(members))


# Supervisor routing function
def supervisor_node(state: SupervisorState) -> SupervisorState:
    """Supervisor node that decides which agent to call next."""
    messages = [
        {"role": "system", "content": system_prompt},
    ] + state["messages"]
    
    response = llm.invoke(messages)
    
    # Extract the next agent from the response
    # For now, we'll use a simple approach where the LLM response should contain the agent name
    next_agent = "FINISH"
    for member in members:
        if member in response.content:
            next_agent = member
            break
    
    return {"next": next_agent}


# Agent node wrapper functions
def constitution_node(state: SupervisorState) -> SupervisorState:
    """Constitution agent node."""
    result = constitution_agent.invoke(state)
    return {"messages": result["messages"]}


def civil_node(state: SupervisorState) -> SupervisorState:
    """Civil law agent node."""
    result = civil_agent.invoke(state)
    return {"messages": result["messages"]}


def criminal_node(state: SupervisorState) -> SupervisorState:
    """Criminal law agent node."""
    result = criminal_agent.invoke(state)
    return {"messages": result["messages"]}


def english_node(state: SupervisorState) -> SupervisorState:
    """English law agent node."""
    result = english_agent.invoke(state)
    return {"messages": result["messages"]}


def kandyan_node(state: SupervisorState) -> SupervisorState:
    """Kandyan law agent node."""
    result = kandyan_agent.invoke(state)
    return {"messages": result["messages"]}


def roman_dutch_node(state: SupervisorState) -> SupervisorState:
    """Roman-Dutch law agent node."""
    result = roman_dutch_agent.invoke(state)
    return {"messages": result["messages"]}


def thesawalamai_node(state: SupervisorState) -> SupervisorState:
    """Thesawalamai law agent node."""
    result = thesawalamai_agent.invoke(state)
    return {"messages": result["messages"]}


def muslim_node(state: SupervisorState) -> SupervisorState:
    """Muslim law agent node."""
    result = muslim_agent.invoke(state)
    return {"messages": result["messages"]}


def penal_code_node(state: SupervisorState) -> SupervisorState:
    """Penal code agent node."""
    result = penal_code_agent.invoke(state)
    return {"messages": result["messages"]}


# Router function for conditional edges
def router(state: SupervisorState) -> Literal[
    "constitution_agent",
    "civil_agent",
    "criminal_agent",
    "english_agent",
    "kandyan_agent",
    "roman_dutch_agent",
    "thesawalamai_agent",
    "muslim_agent",
    "penal_code_agent",
    "FINISH",
]:
    """Route to the next agent based on supervisor decision."""
    return state["next"]


# Build the supervisor graph
workflow = StateGraph(SupervisorState)

# Add nodes
workflow.add_node("supervisor", supervisor_node)
workflow.add_node("constitution_agent", constitution_node)
workflow.add_node("civil_agent", civil_node)
workflow.add_node("criminal_agent", criminal_node)
workflow.add_node("english_agent", english_node)
workflow.add_node("kandyan_agent", kandyan_node)
workflow.add_node("roman_dutch_agent", roman_dutch_node)
workflow.add_node("thesawalamai_agent", thesawalamai_node)
workflow.add_node("muslim_agent", muslim_node)
workflow.add_node("penal_code_agent", penal_code_node)

# Add edges from START to supervisor
workflow.add_edge(START, "supervisor")

# Add conditional edges from supervisor to agents or END
workflow.add_conditional_edges(
    "supervisor",
    router,
    {
        "constitution_agent": "constitution_agent",
        "civil_agent": "civil_agent",
        "criminal_agent": "criminal_agent",
        "english_agent": "english_agent",
        "kandyan_agent": "kandyan_agent",
        "roman_dutch_agent": "roman_dutch_agent",
        "thesawalamai_agent": "thesawalamai_agent",
        "muslim_agent": "muslim_agent",
        "penal_code_agent": "penal_code_agent",
        "FINISH": END,
    }
)

# Add edges from each agent back to supervisor
for member in members:
    workflow.add_edge(member, "supervisor")

# Compile the graph with checkpointer
supervisor_checkpointer = InMemorySaver()
supervisor_agent = workflow.compile(checkpointer=supervisor_checkpointer)


# Export the supervisor agent as the main interface
__all__ = ["supervisor_agent"]
