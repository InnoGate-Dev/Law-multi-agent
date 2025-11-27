from langgraph.prebuilt import create_react_agent
from tool.constitution import rectrive_from_constitusion
from prompt.constitusion_prompt import CONSTITUSION_SYSTEM_PROMPT
from core.llm import llm
from langgraph.checkpoint.memory import InMemorySaver

from deepagents import create_deep_agent

tools = [rectrive_from_constitusion]



checkpointer = InMemorySaver()

agent = create_deep_agent(
    llm, 
    tools, 
    system_prompt=CONSTITUSION_SYSTEM_PROMPT, 
    checkpointer=checkpointer
)