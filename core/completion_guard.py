"""
Safety net for the ANSWER-generation calls (generator_node / generator_node_pro /
generator_node_reasonor in graph.py).

Fix #1 in config.py (a buffered `max_tokens` hard cap above the prompt's stated
length target) should make truncation rare. This module exists to catch the
remaining edge cases (e.g. a plan with an unusually high number of sub-questions)
without silently shipping a cut-off answer, and without paying for a full
regeneration from scratch.

How it works:
1. ANSWER_AGENT_PROMPT always requires the fixed disclaimer sentence as the
   LAST thing in a complete response. That gives us a free, reliable
   truncation check: if the disclaimer isn't present, the response was cut
   off — regardless of what the API's `finish_reason` says.
2. If it's missing, we resend the exact same conversation to DeepSeek's Chat
   Prefix Completion (beta) endpoint with the partial answer as an
   `assistant` message with `"prefix": True`. DeepSeek continues generating
   from exactly that point instead of starting over.
   Docs: https://api-docs.deepseek.com/guides/chat_prefix_completion
   ("This feature can also be used to concatenate messages that were
   truncated due to reaching the max_tokens limit and resend the request to
   continue the truncated content.")

Requires the `openai` package (already a transitive dependency of
langchain-deepseek / langchain-openai; `pip install openai --break-system-packages`
if it's ever missing on its own).
"""

from openai import OpenAI
from langchain_core.messages import BaseMessage, AIMessage

from core.logger import get_logger
from config import DEEPSEEK_API_KEY

logger = get_logger(__name__)

# Keep this in sync with DISCLAIMER_TEXT in prompt/answer_agent_prompt.py.
DISCLAIMER_MARKER = "does not constitute professional legal advice"

_beta_client = OpenAI(
    api_key=DEEPSEEK_API_KEY,
    base_url="https://api.deepseek.com/beta",
)

_ROLE_MAP = {"human": "user", "ai": "assistant", "system": "system", "tool": "tool"}


def _lc_messages_to_openai(messages: list[BaseMessage]) -> list[dict]:
    """Convert LangChain message objects into plain OpenAI-format dicts."""
    out = []
    for m in messages:
        role = _ROLE_MAP.get(getattr(m, "type", ""), "user")
        content = getattr(m, "content", "") or ""
        out.append({"role": role, "content": content})
    return out


def is_truncated(message_content: str) -> bool:
    """A complete answer always ends with the mandatory disclaimer. If it's
    missing, the response was cut off before finishing."""
    return DISCLAIMER_MARKER not in (message_content or "")


def complete_truncated_answer(
    original_messages: list[BaseMessage],
    partial_content: str,
    model: str,
    continuation_max_tokens: int = 400,
) -> str:
    """Continue a truncated answer from exactly where it stopped and return
    the full stitched-together text. Any failure here is logged and the
    original partial content is returned unchanged, so a continuation-call
    problem never breaks the main response path."""
    try:
        payload = _lc_messages_to_openai(original_messages)
        payload.append({"role": "assistant", "content": partial_content, "prefix": True})

        resp = _beta_client.chat.completions.create(
            model=model,
            messages=payload,
            max_tokens=continuation_max_tokens,
        )
        continuation = resp.choices[0].message.content or ""
        logger.warning(
            "complete_truncated_answer() — original response was truncated; "
            "continued it via Chat Prefix Completion (+%d chars)",
            len(continuation),
        )
        return partial_content + continuation
    except Exception:
        logger.exception(
            "complete_truncated_answer() — continuation call failed, returning partial content as-is"
        )
        return partial_content


def finalize_generation(
    agent_response_state: dict,
    prompt: list[BaseMessage],
    model_name: str,
    continuation_max_tokens: int = 400,
) -> AIMessage:
    """Take the raw output of a response_agent.invoke(...) call, check it for
    truncation, and — if needed — complete it. Always returns a usable,
    complete AIMessage."""
    final_response_msg = agent_response_state["messages"][-1]
    content = getattr(final_response_msg, "content", "") or ""

    if not is_truncated(content):
        return final_response_msg

    full_content = complete_truncated_answer(
        original_messages=prompt,
        partial_content=content,
        model=model_name,
        continuation_max_tokens=continuation_max_tokens,
    )
    return AIMessage(
        content=full_content,
        additional_kwargs=getattr(final_response_msg, "additional_kwargs", {}) or {},
    )
