import uuid
import json
import asyncio
import datetime
from typing import List, Optional, Dict
from fastapi import FastAPI, Request, HTTPException
from fastapi.middleware.cors import CORSMiddleware
import langsmith
from langsmith import traceable
from langsmith.run_helpers import get_current_run_tree
from langchain_core.callbacks import CallbackManager
from langchain_core.tracers import LangChainTracer
from pydantic import BaseModel
from sse_starlette.sse import EventSourceResponse

from config import config
from config import STD_ALLOW_REASONING, PRO_ALLOW_REASONING
from core.logger import get_logger
from core.jwt_auth import verify_agent_token, require_pro, get_token_limits
from core.tracing import ls_client, trace_metadata, build_tags, is_tracing_enabled
from agent.graph import std_agent, pro_agent, pro_reasoner_agent
from tool.rectrive_data import get_vector_store
import re

logger = get_logger(__name__)


def normalize_llm_content(content: str) -> str:
    """Normalize LLM output to plain Markdown.

    In production the model sometimes ignores the "respond in Markdown only"
    instruction and returns a JSON object (optionally wrapped in a ```json
    code fence).  This function detects that case and converts the structured
    JSON into a readable Markdown string so the frontend always receives
    human-readable text.

    Handled shapes
    ──────────────
    • Plain Markdown string            → returned as-is
    • ```json\\n{...}\\n```             → JSON stripped, then converted
    • ```markdown\\n...\\n```           → outer fence stripped, returned
    • Raw JSON string starting with {  → converted directly
    """
    if not content:
        return content

    stripped = content.strip()

    # ── 1. Strip ```json ... ``` or ```markdown ... ``` fences ───────────────
    json_fence_match = re.match(
        r"^```(?:json|JSON)\s*\n([\s\S]*?)\n?```\s*$", stripped
    )
    markdown_fence_match = re.match(
        r"^```(?:markdown|MARKDOWN)\s*\n([\s\S]*?)\n?```\s*$", stripped
    )

    if json_fence_match:
        inner = json_fence_match.group(1).strip()
    elif markdown_fence_match:
        # Already markdown — just unwrap the fence
        return markdown_fence_match.group(1).strip()
    else:
        inner = stripped

    # ── 2. Try to parse as JSON ───────────────────────────────────────────────
    if not (inner.startswith("{") or inner.startswith("[")):
        # Not JSON — return the (already stripped) content as-is
        return inner

    try:
        parsed = json.loads(inner)
    except json.JSONDecodeError:
        # Looks like JSON but isn't valid — return cleaned string
        return inner

    # ── 3. Convert the structured JSON to Markdown ────────────────────────────
    # Expected shape (from ANSWER_AGENT_PROMPT):
    # {
    #   "executive_summary": "...",
    #   "sub_answers": [
    #     {
    #       "sub_question_id": "sq_1",
    #       "question_addressed": "...",
    #       "answer": "...",
    #       "cited_sources": ["...", ...]
    #     }
    #   ]
    # }
    if not isinstance(parsed, dict):
        return inner  # Unexpected shape — bail out

    lines: list[str] = []

    # Executive summary
    summary = parsed.get("executive_summary") or parsed.get("summary") or parsed.get("answer")
    if summary:
        lines.append(f"## Summary\n\n{summary}\n")

    # Sub-answers
    sub_answers = parsed.get("sub_answers") or parsed.get("answers") or []
    if isinstance(sub_answers, list):
        for idx, sub in enumerate(sub_answers, start=1):
            if not isinstance(sub, dict):
                continue
            question = sub.get("question_addressed") or sub.get("question") or f"Question {idx}"
            answer = sub.get("answer") or sub.get("content") or ""
            sources = sub.get("cited_sources") or sub.get("sources") or []

            lines.append(f"### {question}\n\n{answer}\n")

            if sources:
                lines.append("**Sources:**")
                for src in sources:
                    lines.append(f"- {src}")
                lines.append("")  # blank line after sources

    # Fallback: output / text / content keys
    if not lines:
        fallback = (
            parsed.get("output")
            or parsed.get("text")
            or parsed.get("content")
            or parsed.get("response")
        )
        if fallback:
            return str(fallback)
        # Last resort: pretty-print as a code block so it at least renders
        return f"```json\n{json.dumps(parsed, indent=2)}\n```"

    return "\n".join(lines)


app = FastAPI(title="LawAI API")

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# In-memory store for pending chats and cancelled sessions
pending_chats: Dict[str, dict] = {}
cancelled_sessions: set[str] = set()

@app.post("/api/chat/{session_id}/stop")
async def stop_chat_stream(session_id: str):
    """Endpoint to explicitly cancel an in-progress chat session."""
    logger.info("Stop request received for session %s", session_id)
    cancelled_sessions.add(session_id)
    return {"status": "stopped", "session_id": session_id}


@app.on_event("startup")
async def prewarm_vector_stores():
    """Pre-warm all vector store collections once at server startup.
    This ensures QdrantClient and the embedding model are only ever
    created once, not re-initialised on every incoming request.
    """
    collections = [
        config.CIVIL_COLLECTION_NAME,
        config.ROMAN_COLLECTION_NAME,
        config.PENAL_CODE_COLLECTION_NAME,
        config.THESAWALAME_COLLECTION_NAME,
        config.MUSLIM_COLLECTION_NAME,
        config.KANDY_COLLECTION_NAME,
        config.CRIMINAL_COLLECTION_NAME,
        config.CONSTITUTION_COLLECTION_NAME,
        config.EVIDENCE_COLLECTION_NAME,
    ]
    logger.info("Pre-warming %d vector store collection(s)...", len(collections))
    for name in collections:
        get_vector_store(name)
    logger.info("All vector stores ready.")

class ChatRequest(BaseModel):
    message: str
    session_id: str
    history: Optional[List[dict]] = []
    reasoning: Optional[bool] = False

@traceable(
    name="Documnet_vectoring",
    run_type="tool",
    tags=["document", "vectoring"],
)
def Documnet_vectoring(pdf_path: str, collection_name: str):
    logger.info("Processing document: %s → collection: %s", pdf_path, collection_name)
    vector_store = get_vector_store(collection_name)
    documents = vector_store.load_documents(pdf_path)
    chunks = vector_store.split_documents(documents)
    logger.info("Indexing %d chunk(s) into '%s'…", len(chunks), collection_name)
    vector_store.index_documents(chunks)
    logger.info("Document vectoring complete for '%s'", pdf_path)

@app.post("/api/stdchat")
async def chat_setup(request: Request, body: ChatRequest):
    """
    Standard (free / all tiers) chat setup.
    Validates the Agent JWT; reasoning is blocked for non-pro callers.
    """
    # ── JWT authentication ──────────────────────────────────────────────────
    payload = verify_agent_token(request)
    user_id = payload.get("userId", "anonymous")
    sub_type = payload.get("subscriptionType", "free")

    logger.info(
        "Std chat request — user=%s plan=%s session=%s",
        user_id, sub_type, body.session_id
    )

    # Reasoning is a pro-only feature — reject if standard tier tries to enable it
    if body.reasoning and not STD_ALLOW_REASONING:
        # Allow if caller is actually on a pro plan (they may call std endpoint)
        if sub_type not in ("pro-individual", "pro-team"):
            raise HTTPException(
                status_code=403,
                detail="Reasoning workflow is only available on the Pro plan."
            )

    chat_data = body.model_dump()
    chat_data["token_limits"] = get_token_limits(payload)
    # Store subscription type so the stream handler can pick the right graph
    chat_data["subscription_type"] = sub_type
    # Propagate user_id for downstream LangSmith metadata
    chat_data["user_id"] = user_id

    # ── Input length guard ───────────────────────────────────────────────────
    # ~4 chars per token heuristic; mirrors the frontend counter
    estimated_input_tokens = len(body.message) // 4 + 1
    max_input = chat_data["token_limits"]["max_input_tokens"]
    if estimated_input_tokens > max_input:
        raise HTTPException(
            status_code=400,
            detail=(
                f"Message too long. Your plan allows up to {max_input} input tokens "
                f"(~{max_input * 4} characters). "
                f"Estimated: {estimated_input_tokens} tokens."
            )
        )

    # ── LangSmith: trace the chat setup as a lightweight span ───────────────
    if is_tracing_enabled():
        with langsmith.trace(
            name="chat_setup",
            run_type="chain",
            project_name=None,   # uses LANGSMITH_PROJECT from env
            tags=build_tags(subscription_type=sub_type, extra_tags=["endpoint:stdchat"]),
            metadata=trace_metadata(
                session_id=body.session_id,
                user_id=user_id,
                subscription_type=sub_type,
                endpoint="/api/stdchat",
            ),
            inputs={"session_id": body.session_id, "message_len": len(body.message), "reasoning": body.reasoning},
        ) as run:
            run.end(outputs={"status": "queued"})

    pending_chats[body.session_id] = chat_data
    return {"status": "success", "session_id": body.session_id}


# @app.post("/api/reasonorchat")
# async def chat_setup_reasonor(request: Request, body: ChatRequest):
#     """
#     Pro-only reasoning chat setup.
#     Validates the Agent JWT and enforces pro-tier subscription.
#     """
#     # ── JWT authentication + pro gate ──────────────────────────────────────
#     payload = verify_agent_token(request)
#     require_pro(payload)  # raises 403 for free tier

#     logger.info(
#         "Pro/reasoner chat request — user=%s plan=%s session=%s",
#         payload.get("userId"), payload.get("subscriptionType"), body.session_id
#     )

#     # PRO_ALLOW_REASONING is always True but kept explicit for clarity
#     if not PRO_ALLOW_REASONING:
#         raise HTTPException(
#             status_code=403,
#             detail="Reasoning workflow is currently disabled."
#         )

#     chat_data = body.model_dump()
#     chat_data["reasoning"] = True          # Force reasoning for this endpoint
#     chat_data["token_limits"] = get_token_limits(payload)
#     # Store subscription type so the stream handler can pick the right graph
#     chat_data["subscription_type"] = payload.get("subscriptionType", "free")

#     # ── Input length guard ───────────────────────────────────────────────────
#     estimated_input_tokens = len(body.message) // 4 + 1
#     max_input = chat_data["token_limits"]["max_input_tokens"]
#     if estimated_input_tokens > max_input:
#         raise HTTPException(
#             status_code=400,
#             detail=(
#                 f"Message too long. Your plan allows up to {max_input} input tokens "
#                 f"(~{max_input * 4} characters). "
#                 f"Estimated: {estimated_input_tokens} tokens."
#             )
#         )

#     pending_chats[body.session_id] = chat_data
#     return {"status": "success", "session_id": body.session_id}


@app.get("/api/chat/{session_id}/stream")
async def chat_stream_default(request: Request, session_id: str):
    """Fallback unified stream endpoint."""
    return await handle_chat_stream(request, session_id)

@app.get("/api/chat/std/{session_id}/stream")
async def chat_stream_std(request: Request, session_id: str):
    """Explicit standard stream endpoint."""
    return await handle_chat_stream(request, session_id, force_reasoning=False)

# @app.get("/api/chat/pro/{session_id}/stream")
# async def chat_stream_pro(request: Request, session_id: str):
#     """Explicit pro/reasoner stream endpoint."""
#     return await handle_chat_stream(request, session_id, force_reasoning=True)

async def handle_chat_stream(request: Request, session_id: str, force_reasoning: Optional[bool] = None):
    if session_id not in pending_chats:
        logger.warning("Session %s not found in pending_chats", session_id)
        async def error_gen():
            yield {"data": json.dumps({"type": "error", "content": "Session not found"})}
        return EventSourceResponse(error_gen())

    chat_data = pending_chats.pop(session_id)
    message = chat_data["message"]
    history = chat_data["history"]
    user_id = chat_data.get("user_id", "anonymous")

    # Select the correct agent graph:
    #   - reasoning=True  + pro user  → pro_reasoner_agent (deepseek-reasoner)
    #   - reasoning=False + pro user  → pro_agent           (deepseek-pro-chat)
    #   - standard / free user        → std_agent           (deepseek-chat)
    use_reasoning = force_reasoning if force_reasoning is not None else chat_data.get("reasoning", False)
    sub_type = chat_data.get("subscription_type", "free")
    is_pro = sub_type in ("pro-individual", "pro-team")

    if use_reasoning:
        selected_agent = pro_reasoner_agent
        agent_label = "pro-reasoner"
        model_name = "deepseek-reasoner"
    elif is_pro:
        selected_agent = pro_agent
        agent_label = "pro"
        model_name = "deepseek-chat-pro"
    else:
        selected_agent = std_agent
        agent_label = "standard"
        model_name = "deepseek-chat"

    logger.info(
        "Using '%s' workflow for session %s (reasoning=%s, streaming)",
        agent_label, session_id, use_reasoning
    )

    # ── Build shared LangSmith context for the entire stream span ────────────
    _run_metadata = trace_metadata(
        session_id=session_id,
        user_id=user_id,
        subscription_type=sub_type,
        agent_label=agent_label,
        model_name=model_name,
        endpoint="chat_stream",
    )
    _run_tags = build_tags(
        agent_label=agent_label,
        subscription_type=sub_type,
        extra_tags=["stream", "sse"],
    )

    async def event_generator():
        thread_id = session_id

        # Format messages for LangGraph
        messages = []
        if history:
            for msg in history:
                messages.append({"role": msg["role"], "content": msg["content"]})

        messages.append({"role": "user", "content": message})

        # ── LangSmith: create a parent run via the client directly ───────────
        # Using ls_client.create_run + update_run is the most reliable way to
        # guarantee the output is flushed — the context manager approach can
        # swallow outputs when used with async generators.
        parent_run_id: Optional[uuid.UUID] = None
        if is_tracing_enabled() and ls_client is not None:
            try:
                parent_run_id = uuid.uuid4()
                ls_client.create_run(
                    id=parent_run_id,
                    name=f"chat_stream[{agent_label}]",
                    run_type="chain",
                    project_name=None,  # uses LANGSMITH_PROJECT from env
                    tags=_run_tags,
                    extra={"metadata": _run_metadata},
                    inputs={
                        "session_id": session_id,
                        "message": message,
                        "history_turns": len(history) if history else 0,
                        "agent_label": agent_label,
                        "use_reasoning": use_reasoning,
                    },
                    start_time=datetime.datetime.now(datetime.timezone.utc),
                )
                logger.debug("LangSmith parent run created: %s", parent_run_id)
            except Exception as exc:
                logger.warning("LangSmith create_run failed (non-fatal): %s", exc)
                parent_run_id = None

        # Build a LangChain callback that links child spans to the parent run.
        # This makes every @traceable node inside LangGraph appear as a
        # child of the chat_stream parent span in LangSmith.
        langchain_config: dict = {"configurable": {"thread_id": thread_id}}
        if parent_run_id is not None and ls_client is not None:
            try:
                tracer = LangChainTracer(
                    project_name=None,  # uses LANGSMITH_PROJECT
                    client=ls_client,
                )
                # Inject the parent run so child traces nest correctly
                tracer.order_map = {}  # reset order map
                callback_manager = CallbackManager(handlers=[tracer])
                langchain_config["callbacks"] = callback_manager
                langchain_config["run_id"] = parent_run_id
            except Exception as exc:
                logger.warning("LangSmith callback setup failed (non-fatal): %s", exc)

        output_content: str = ""
        nodes_visited: list = []
        error_occurred: Optional[Exception] = None

        try:
            logger.info("Starting stream for session %s", session_id)

            async for event in selected_agent.astream(
                {"messages": messages},
                stream_mode="updates",
                config=langchain_config,
            ):
                if session_id in cancelled_sessions or await request.is_disconnected():
                    logger.info("Session %s was cancelled or disconnected. Aborting agent run loop.", session_id)
                    break

                for node_name, updates in event.items():
                    # Map node names to user-friendly status updates
                    status_map = {
                        "planner": "Planning the response...",
                        "retriever": "Searching verified Sri Lankan statutes...",
                        "generator": "Synthesizing legal advice..."
                    }

                    nodes_visited.append(node_name)

                    if node_name in status_map:
                        yield {
                            "data": json.dumps({
                                "type": "status",
                                "content": status_map[str(node_name)]
                            })
                        }

                    if node_name == "generator" and "messages" in updates:
                        last_msg = updates["messages"][-1]
                        raw_content = getattr(last_msg, "content", "")

                        # Diagnostic log — helps identify production content format issues
                        logger.info(
                            "generator raw_content — session=%s type=%s preview=%r",
                            session_id,
                            type(raw_content).__name__,
                            (str(raw_content)[:200] if raw_content else ""),
                        )

                        if isinstance(raw_content, list):
                            text_parts = []
                            for block in raw_content:
                                if isinstance(block, dict):
                                    block_type = block.get("type", "")
                                    # Only include actual text content, skip thinking/reasoning blocks
                                    if block_type == "text":
                                        text_parts.append(block.get("text", ""))
                                    elif block_type not in ("thinking", "reasoning_content"):
                                        # Unknown block type — try to extract any text value
                                        text_parts.append(block.get("text", block.get("content", "")))
                                else:
                                    text_parts.append(str(block))
                            raw_text = "".join(text_parts)
                        else:
                            raw_text = str(raw_content) if raw_content else ""

                        # ── Normalise: strip ```json fences / convert JSON → Markdown
                        content = normalize_llm_content(raw_text)
                        output_content = content  # capture for LangSmith trace output

                        if content:
                            logger.info(
                                "Yielding token for session %s (%d chars)",
                                session_id, len(content)
                            )
                            yield {
                                "data": json.dumps({
                                    "type": "token",
                                    "content": content
                                })
                            }
                        else:
                            logger.warning(
                                "Generator node produced empty content for session %s. "
                                "raw_content type=%s value=%r",
                                session_id, type(raw_content).__name__, raw_content
                            )

            yield {
                "data": json.dumps({"type": "done"})
            }
            logger.info("Stream complete for session %s", session_id)

        except Exception as e:
            logger.error("Error in event_generator for session %s: %s", session_id, e, exc_info=True)
            error_occurred = e
            error_msg = str(e)
            if "429" in error_msg or "ResourceExhausted" in error_msg or "quota" in error_msg.lower() or "rate limit" in error_msg.lower():
                error_msg = "API Rate limit exceeded. Please wait a moment and try again."
            yield {
                "data": json.dumps({"type": "error", "content": error_msg})
            }

        finally:
            cancelled_sessions.discard(session_id)
            # ── Always close the LangSmith parent run with captured output ───
            if parent_run_id is not None and ls_client is not None:
                try:
                    end_time = datetime.datetime.now(datetime.timezone.utc)
                    if error_occurred is not None:
                        ls_client.update_run(
                            run_id=parent_run_id,
                            outputs={"output": output_content or "", "nodes_visited": nodes_visited},
                            error=str(error_occurred),
                            end_time=end_time,
                        )
                    else:
                        ls_client.update_run(
                            run_id=parent_run_id,
                            outputs={
                                "output": output_content,
                                "nodes_visited": nodes_visited,
                                "output_chars": len(output_content),
                            },
                            end_time=end_time,
                        )
                    logger.debug(
                        "LangSmith parent run %s closed — output_chars=%d nodes=%s",
                        parent_run_id, len(output_content), nodes_visited
                    )
                except Exception as exc:
                    logger.warning("LangSmith update_run failed (non-fatal): %s", exc)

    return EventSourceResponse(event_generator())

@app.get("/health")
async def health_check():
    return {
        "status": "ok",
        "langsmith_tracing": is_tracing_enabled(),
    }

if __name__ == "__main__":
    import uvicorn
    logger.info("Starting LawAI API server...")
    uvicorn.run(app, host="0.0.0.0", port=8000)
