from deepagents import create_deep_agent
from langgraph.checkpoint.memory import InMemorySaver

from core.llm import llm
from prompt import (
    CIVIL_LAW_PROMPT,
    CONSTITUSION_SYSTEM_PROMPT,
    CRIMINAL_LAW_SYSTEM_PROMPT,
    ENGLISH_LAW_SYSTEM_PROMPT,
    KANDYAN_LAW_PROMPT,
    MUSLIM_LAW_PROMPT,
    ROMAN_DUTCH_SYSTEM_PROMPT,
    THESAWALAMAI_PROMPT,
)
from tool.constitution import rectrive_from_constitusion

Constitution_tools = [rectrive_from_constitusion]


constitution_checkpointer = InMemorySaver()
civil_checkpointer = InMemorySaver()
english_checkpointer = InMemorySaver()
criminal_checkpointer = InMemorySaver()
kandy_checkpointer = InMemorySaver()
roman_checkpointer = InMemorySaver()
thesawalame_checkpointer = InMemorySaver()
muslim_checkpointer = InMemorySaver()

constituion_agent = create_deep_agent(
    llm,
    Constitution_tools,
    system_prompt=CONSTITUSION_SYSTEM_PROMPT,
    checkpointer=constitution_checkpointer,
)

civil_agent = create_deep_agent(
    llm,
    tools,
    system_prompt=CIVIL_LAW_PROMPT,
    checkpointer=civil_checkpointer,
)

criminal_agent = create_deep_agent(
    llm,
    tools,
    system_prompt=CRIMINAL_LAW_SYSTEM_PROMPT,
    checkpointer=criminal_checkpointer,
)

english_agent = create_deep_agent(
    llm,
    tools,
    system_prompt=ENGLISH_LAW_SYSTEM_PROMPT,
    checkpointer=english_checkpointer,
)

kandy_agent = create_deep_agent(
    llm,
    tools,
    system_prompt=KANDYAN_LAW_PROMPT,
    checkpointer=kandy_checkpointer,
)

roman_dutch_agent = create_deep_agent(
    llm,
    tools,
    system_prompt=ROMAN_DUTCH_SYSTEM_PROMPT,
    checkpointer=roman_checkpointer,
)

thesawalamai_agent = create_deep_agent(
    llm,
    tools,
    system_prompt=THESAWALAMAI_PROMPT,
    checkpointer=thesawalame_checkpointer,
)

muslim_agent = create_deep_agent(
    llm,
    tools,
    system_prompt=MUSLIM_LAW_PROMPT,
    checkpointer=muslim_checkpointer,
)

# convenience mapping of agents for easier lookup
agents = {
    "constitution": constituion_agent,
    "civil": civil_agent,
    "criminal": criminal_agent,
    "english": english_agent,
    "kandy": kandy_agent,
    "roman_dutch": roman_dutch_agent,
    "thesawalamai": thesawalamai_agent,
    "muslim": muslim_agent,
}
