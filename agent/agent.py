import os
import sys
import time

# Add the project root to sys.path to allow importing sibling modules like 'core', 'tool', etc.
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from langchain.agents import create_agent
from langchain_core.messages import SystemMessage
from tool.rectrive_data import (
    retrieve_from_civil_law,
    retrieve_from_roman_dutch_law,
    retrieve_from_penal_code,
    retrieve_from_thesawalamai_law,
    retrieve_from_muslim_law,
    retrieve_from_kandyan_law,
    retrieve_from_criminal_law,
    retrieve_from_constitution,
    retrieve_from_evidence_law,
)

from core.logger import get_logger
from core.llm import deepseek_llm, deepseek_pro_llm, deepseek_reasonor, deepseek_llm_for_rectrival
from core.exceptions import AgentInitialisationError
from response.answer_responce_model import AnswerOutput

from prompt import PLANNER_AGENT_PROMPT, RETRIEVAL_AGENT_PROMPT, ANSWER_AGENT_PROMPT

logger = get_logger(__name__)

tools = [
    retrieve_from_civil_law,
    retrieve_from_roman_dutch_law,
    retrieve_from_penal_code,
    retrieve_from_thesawalamai_law,
    retrieve_from_muslim_law,
    retrieve_from_kandyan_law,
    retrieve_from_criminal_law,
    retrieve_from_constitution,
    retrieve_from_evidence_law,
]


def _create_agent_safe(llm, label: str, tools=None, system_prompt=None):
    """Wrap create_agent() with error handling and logging.

    Raises:
        AgentInitialisationError: If the agent cannot be created.
    """
    kwargs = {"system_prompt": system_prompt} if system_prompt else {}
    if tools is not None:
        kwargs["tools"] = tools
    try:
        agent = create_agent(llm, **kwargs)
        logger.debug("Agent '%s' created successfully.", label)
        return agent
    except Exception as exc:
        logger.error(
            "Failed to create agent '%s': %s", label, exc, exc_info=True
        )
        raise AgentInitialisationError(
            f"Cannot create agent '{label}': {exc}"
        ) from exc


# ── Standard plan agents (deepseek-chat, free-tier token limits) ──────────────
planner_agent    = _create_agent_safe(deepseek_llm,               label="std-planner",  system_prompt=PLANNER_AGENT_PROMPT)
rectrival_agent  = _create_agent_safe(deepseek_llm_for_rectrival,  label="std-retrieval", tools=tools, system_prompt=RETRIEVAL_AGENT_PROMPT)

# ── Pro plan agents (deepseek-chat, pro-tier token limits) ────────────────────
pro_planner_agent   = _create_agent_safe(deepseek_pro_llm,             label="pro-planner",  system_prompt=PLANNER_AGENT_PROMPT)
pro_rectrival_agent = _create_agent_safe(deepseek_llm_for_rectrival,   label="pro-retrieval", tools=tools, system_prompt=RETRIEVAL_AGENT_PROMPT)


def _create_structured_response_agent(llm, label: str):
    """Build a structured-output chain for the Answer Generator.

    Primary path: `.with_structured_output(AnswerOutput)` forces the LLM to
    return a validated Pydantic `AnswerOutput` object.

    Fallback path: if structured parsing fails (e.g., malformed JSON from LLM,
    API error), the function retries with a plain `.invoke()` call and
    constructs a minimal `AnswerOutput` from the raw text response. This
    ensures the stream never ends silently with no content.

    Returns a callable that accepts `{"messages": [...]}` and returns
    `{"messages": [AnswerOutput]}`.
    """
    try:
        structured_llm = llm.with_structured_output(AnswerOutput)
        plain_llm = llm  # Kept for fallback use
        system_msg = SystemMessage(content=ANSWER_AGENT_PROMPT)
        logger.debug("Structured response agent '%s' created successfully.", label)

        def invoke(state: dict) -> dict:
            messages = [system_msg] + list(state.get("messages", []))
            msg_count = len(messages)

            logger.debug(
                "Agent '%s' invoking structured LLM (message_count=%d).",
                label, msg_count,
            )

            # ── Primary: structured output ───────────────────────────────────
            t0 = time.monotonic()
            try:
                answer_output: AnswerOutput = structured_llm.invoke(messages)
                elapsed_ms = (time.monotonic() - t0) * 1000

                # Validate the response is a proper AnswerOutput and not empty
                if not isinstance(answer_output, AnswerOutput):
                    logger.error(
                        "Agent '%s' structured_llm returned unexpected type %s "
                        "(expected AnswerOutput) — falling back.",
                        label, type(answer_output).__name__,
                    )
                    raise TypeError(
                        f"Expected AnswerOutput, got {type(answer_output).__name__}"
                    )

                full_answer_len = len(answer_output.full_answer or "")
                exec_summary_len = len(answer_output.executive_summary or "")

                if not answer_output.full_answer:
                    logger.warning(
                        "Agent '%s' structured output has EMPTY full_answer "
                        "(confidence=%s, sub_answers=%d, elapsed=%.1fms) — falling back.",
                        label,
                        answer_output.answer_confidence_overall,
                        len(answer_output.sub_answers),
                        elapsed_ms,
                    )
                    raise ValueError("Structured output returned empty full_answer")

                logger.info(
                    "Agent '%s' structured output OK "
                    "(confidence=%s, sub_answers=%d, full_answer_len=%d, "
                    "exec_summary_len=%d, elapsed=%.1fms).",
                    label,
                    answer_output.answer_confidence_overall,
                    len(answer_output.sub_answers),
                    full_answer_len,
                    exec_summary_len,
                    elapsed_ms,
                )
                return {"messages": [answer_output]}

            except Exception as primary_exc:
                elapsed_ms = (time.monotonic() - t0) * 1000
                logger.warning(
                    "Agent '%s' primary structured invocation FAILED after %.1fms — "
                    "exception_type=%s, detail=%s. Attempting plain-text fallback.",
                    label,
                    elapsed_ms,
                    type(primary_exc).__name__,
                    primary_exc,
                    exc_info=True,
                )

            # ── Fallback: plain text → minimal AnswerOutput ──────────────────
            t1 = time.monotonic()
            try:
                fallback_response = plain_llm.invoke(messages)
                fallback_elapsed_ms = (time.monotonic() - t1) * 1000
                raw_text = getattr(fallback_response, "content", "") or str(fallback_response)
                raw_text_preview = raw_text[:500] if raw_text else ""

                logger.info(
                    "Agent '%s' fallback plain-text invocation succeeded "
                    "(raw_text_len=%d, elapsed=%.1fms). Preview: %r",
                    label,
                    len(raw_text),
                    fallback_elapsed_ms,
                    raw_text_preview,
                )

                if not raw_text:
                    logger.error(
                        "Agent '%s' fallback also produced EMPTY content — "
                        "both structured and fallback paths returned no text.",
                        label,
                    )

                # Build a minimal AnswerOutput so the rest of the pipeline works
                answer_output = AnswerOutput(
                    original_query=str(state.get("messages", [""])[-1]),
                    executive_summary=raw_text[:300] if raw_text else "Unable to generate summary.",
                    sub_answers=[],
                    full_answer=raw_text or "The AI was unable to generate a structured response. Please try again.",
                    answer_confidence_overall="low",
                )
                logger.debug(
                    "Agent '%s' fallback AnswerOutput built "
                    "(full_answer_len=%d, confidence=low).",
                    label, len(answer_output.full_answer),
                )
                return {"messages": [answer_output]}

            except Exception as fallback_exc:
                fallback_elapsed_ms = (time.monotonic() - t1) * 1000
                logger.error(
                    "Agent '%s' fallback plain-text invocation ALSO FAILED after %.1fms — "
                    "exception_type=%s, detail=%s. Both paths exhausted.",
                    label,
                    fallback_elapsed_ms,
                    type(fallback_exc).__name__,
                    fallback_exc,
                    exc_info=True,
                )
                raise

        return invoke
    except Exception as exc:
        logger.error(
            "Failed to create structured response agent '%s': %s", label, exc, exc_info=True
        )
        raise AgentInitialisationError(
            f"Cannot create structured response agent '{label}': {exc}"
        ) from exc


# ── Generator agents — structured output (AnswerOutput) ───────────────────────
# Standard plan generator (free-tier token limits)
response_agent          = _create_structured_response_agent(deepseek_llm,     label="std-generator")
# Pro plan generator — reasoning toggle OFF
pro_response_agent      = _create_structured_response_agent(deepseek_pro_llm, label="pro-generator")
# Pro plan — Reasoning generator (deepseek-reasoner, pro-only)
response_agent_reasonor = _create_structured_response_agent(deepseek_reasonor, label="pro-reasoner-generator")

logger.info("All agents initiated successfully (std + pro + pro-reasoning).")