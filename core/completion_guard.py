"""
Safety net for the ANSWER-generation calls (generator_node / generator_node_pro /
generator_node_reasonor in graph.py).

Fix #1 in config.py (a buffered `max_tokens` hard cap above the prompt's stated
length target) should make truncation rare. This module exists to catch the
remaining edge cases (e.g. a plan with an unusually high number of sub-questions)
without silently shipping a cut-off answer, and without paying for a full
regeneration from scratch.

How it works:
1. The model never writes the disclaimer itself. Instead, ANSWER_AGENT_PROMPT
   tells it to write a short, fixed COMPLETION_MARKER as the very last thing
   once (and only once) the answer is genuinely finished. That's a cheaper and
   more reliable truncation signal than pattern-matching a disclaimer
   paragraph the model could paraphrase slightly — if the marker is missing,
   generation was cut off, full stop.
2. If it's missing, we resend the exact same conversation to DeepSeek's Chat
   Prefix Completion (beta) endpoint with the partial answer as an
   `assistant` message with `"prefix": True`. DeepSeek continues generating
   from exactly that point instead of starting over. This loops (bounded by
   `max_rounds`) since one continuation round is not always enough to finish.
   Docs: https://api-docs.deepseek.com/guides/chat_prefix_completion
   ("This feature can also be used to concatenate messages that were
   truncated due to reaching the max_tokens limit and resend the request to
   continue the truncated content.")
3. Once the marker is found (or `max_rounds` is exhausted and we give up
   anyway), the marker is stripped and the real disclaimer is appended in
   code — unconditionally. This guarantees the exact, compliant disclaimer
   text is present on every single response, even in the worst case where
   generation never fully completes.

Requires the `openai` package (already a transitive dependency of
langchain-deepseek / langchain-openai; `pip install openai --break-system-packages`
if it's ever missing on its own).
"""

import json
from langsmith import traceable
from openai import OpenAI
from langchain_core.messages import BaseMessage, AIMessage, SystemMessage, ToolMessage

from core.logger import get_logger
from config import DEEPSEEK_API_KEY
from prompt.answer_agent_prompt import DISCLAIMER_TEXT, COMPLETION_MARKER

logger = get_logger(__name__)

_beta_client = OpenAI(
    api_key=DEEPSEEK_API_KEY,
    base_url="https://api.deepseek.com/beta",
)


def _content_to_str(content) -> str:
    if isinstance(content, str):
        return content
    if content is None:
        return ""
    return str(content)


def _lc_messages_to_openai(messages: list[BaseMessage], for_prefix_completion: bool = False) -> list[dict]:
    """Convert LangChain message objects into plain OpenAI-format dicts.

    When `for_prefix_completion` is True, any tool_calls and tool-role messages
    are sanitized into standard assistant/user text messages. DeepSeek's prefix
    completion endpoint forbids `tool_calls` attributes or `tool` roles in the
    payload, raising `400 BadRequestError: Function call should not be used with prefix`.
    """
    out = []
    for m in messages:
        if isinstance(m, ToolMessage):
            if for_prefix_completion:
                out.append({
                    "role": "user",
                    "content": f"[Tool Result]: {_content_to_str(m.content)}",
                })
            else:
                out.append({
                    "role": "tool",
                    "content": _content_to_str(m.content),
                    "tool_call_id": m.tool_call_id,
                })
            continue

        if isinstance(m, AIMessage):
            content_str = _content_to_str(m.content)
            entry = {"role": "assistant", "content": content_str}
            tool_calls = getattr(m, "tool_calls", None)

            if tool_calls and not for_prefix_completion:
                entry["tool_calls"] = [
                    {
                        "id": tc["id"],
                        "type": "function",
                        "function": {
                            "name": tc["name"],
                            "arguments": json.dumps(tc.get("args", {})),
                        },
                    }
                    for tc in tool_calls
                ]
            elif tool_calls and for_prefix_completion:
                if not content_str:
                    tool_names = ", ".join(tc.get("name", "tool") for tc in tool_calls)
                    entry["content"] = f"[Executed tool: {tool_names}]"

            if entry["content"] or "tool_calls" in entry:
                out.append(entry)
            continue

        if isinstance(m, SystemMessage):
            out.append({"role": "system", "content": _content_to_str(m.content)})
            continue

        # HumanMessage and anything else not explicitly handled above -> user
        out.append({"role": "user", "content": _content_to_str(getattr(m, "content", ""))})
    return out


def _lc_messages_to_openai_prefix_safe(messages: list[BaseMessage]) -> list[dict]:
    """Like _lc_messages_to_openai but safe for the DeepSeek beta prefix-completion
    endpoint, which rejects any message that contains function-call fields.

    Strategy: drop ToolMessages entirely (their content is already implicit in the
    assistant's narrative) and strip `tool_calls` from AIMessages, keeping only
    their text content.  The resulting history is still coherent enough for the
    model to continue the partial answer from the prefix.
    """
    out = []
    for m in messages:
        # Skip tool-result messages — the beta endpoint cannot handle them.
        if isinstance(m, ToolMessage):
            continue

        if isinstance(m, AIMessage):
            text = _content_to_str(m.content)
            # Only include assistant turns that have actual text; pure tool-call
            # messages (empty content, only tool_calls) add no value here.
            if text.strip():
                out.append({"role": "assistant", "content": text})
            continue

        if isinstance(m, SystemMessage):
            out.append({"role": "system", "content": _content_to_str(m.content)})
            continue

        # HumanMessage and anything else -> user
        out.append({"role": "user", "content": _content_to_str(getattr(m, "content", ""))})
    return out


def is_truncated(message_content: str) -> bool:
    """A complete answer always ends with COMPLETION_MARKER. If it's missing,
    generation was cut off before finishing."""
    return COMPLETION_MARKER not in (message_content or "")


def _strip_marker_and_add_disclaimer(content: str) -> str:
    """Remove the internal completion marker (and anything after it, in case
    of stray trailing text) and append the real disclaimer, verbatim, every
    time — regardless of whether generation ever actually finished cleanly."""
    cleaned = content.split(COMPLETION_MARKER)[0].rstrip()
    return f"{cleaned}\n\n{DISCLAIMER_TEXT}"

@traceable(
    name="complete_truncated_answer",
    run_type="chain",
    tags=["completion", "truncation-fix"],
    metadata={"component": "completion_guard"},
)
def complete_truncated_answer(
    original_messages: list[BaseMessage],
    partial_content: str,
    model: str,
    continuation_max_tokens: int = 600,
    max_rounds: int = 5,
) -> str:
    """Continue a truncated answer from exactly where it stopped and return
    the full stitched-together text (marker still present if it succeeded).
    A single continuation call is often not enough — if the model was cut off
    early (e.g. mid-way through sub-question 2 of 3), 300-400 extra tokens may
    finish that section but still run out before the marker. So this keeps
    requesting continuations, each picking up from the latest stitched text,
    until the marker shows up or `max_rounds` is hit (bounding worst-case
    cost/latency). Any failure is logged and the best content gathered so far
    is returned, so a continuation problem never breaks the main response
    path — the disclaimer will still get appended on top of it regardless."""
    content = partial_content

    for round_num in range(1, max_rounds + 1):
        try:
            payload = _lc_messages_to_openai_prefix_safe(original_messages)
            payload.append({"role": "assistant", "content": content, "prefix": True})

            resp = _beta_client.chat.completions.create(
                model=model,
                messages=payload,
                max_tokens=continuation_max_tokens,
            )
            continuation = resp.choices[0].message.content or ""
            content += continuation
            logger.warning(
                "complete_truncated_answer() — continuation round %d/%d (+%d chars)",
                round_num, max_rounds, len(continuation),
            )
        except Exception:
            logger.exception(
                "complete_truncated_answer() — continuation round %d failed, "
                "returning best content gathered so far",
                round_num,
            )
            return content

        if not is_truncated(content):
            return content

    logger.error(
        "complete_truncated_answer() — still truncated after %d continuation round(s); "
        "shipping best-effort content (disclaimer still guaranteed). Consider raising "
        "the hard max_tokens cap for this tier, or scaling it by plan complexity.",
        max_rounds,
    )
    return content

@traceable(
    name="finalize_generation",
    run_type="chain",
    tags=["completion", "finalize"],
    metadata={"component": "completion_guard"},
)
def finalize_generation(
    agent_response_state: dict,
    prompt: list[BaseMessage],
    model_name: str,
    continuation_max_tokens: int = 600,
    max_rounds: int = 5,
) -> AIMessage:
    """Take the raw output of a response_agent.invoke(...) call, complete it
    if it was truncated, then strip the internal marker and append the real
    disclaimer. Always returns a complete, disclaimer-bearing AIMessage —
    even in the worst case where the model never emits the marker at all."""
    final_response_msg = agent_response_state["messages"][-1]
    content = getattr(final_response_msg, "content", "") or ""

    if is_truncated(content):
        content = complete_truncated_answer(
            original_messages=prompt,
            partial_content=content,
            model=model_name,
            continuation_max_tokens=continuation_max_tokens,
            max_rounds=max_rounds,
        )

    finished_text = _strip_marker_and_add_disclaimer(content)
    return AIMessage(
        content=finished_text,
        additional_kwargs=getattr(final_response_msg, "additional_kwargs", {}) or {},
    )
