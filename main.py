import uuid
import json
import asyncio
import time
from typing import List, Optional, Dict
from fastapi import FastAPI, Request, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sse_starlette.sse import EventSourceResponse

from config import config
from config import STD_ALLOW_REASONING, PRO_ALLOW_REASONING
from core.logger import get_logger
from core.jwt_auth import verify_agent_token, require_pro, get_token_limits
from core.exceptions import LawAgentError, VectorStoreError
from agent.graph import std_agent, pro_agent, pro_reasoner_agent
from tool.rectrive_data import get_vector_store
from response.answer_responce_model import AnswerOutput

logger = get_logger(__name__)

app = FastAPI(title="LawAI API")

# ── CORS ──────────────────────────────────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# In-memory store for pending chats
pending_chats: Dict[str, dict] = {}


# ── Request logging middleware ────────────────────────────────────────────────

@app.middleware("http")
async def request_logging_middleware(request: Request, call_next):
    """Log every incoming request and its response status + duration."""
    start = time.monotonic()
    method = request.method
    path = request.url.path

    logger.info("→ %s %s", method, path)
    try:
        response = await call_next(request)
    except Exception as exc:
        elapsed = (time.monotonic() - start) * 1000
        logger.error(
            "✗ %s %s — unhandled exception after %.1fms: %s",
            method, path, elapsed, exc, exc_info=True,
        )
        raise

    elapsed = (time.monotonic() - start) * 1000
    logger.info("← %s %s %d (%.1fms)", method, path, response.status_code, elapsed)
    return response


# ── Global exception handler ──────────────────────────────────────────────────

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """Catch any unhandled exception, log it, and return a structured JSON error."""
    logger.error(
        "Unhandled exception on %s %s: %s",
        request.method, request.url.path, exc, exc_info=True,
    )
    return JSONResponse(
        status_code=500,
        content={
            "error": "An unexpected internal server error occurred.",
            "code": "INTERNAL_SERVER_ERROR",
        },
    )


@app.exception_handler(LawAgentError)
async def law_agent_exception_handler(request: Request, exc: LawAgentError):
    """Convert domain-level LawAgentError into a 503 response."""
    logger.error(
        "LawAgentError on %s %s: %s",
        request.method, request.url.path, exc, exc_info=True,
    )
    return JSONResponse(
        status_code=503,
        content={
            "error": str(exc),
            "code": type(exc).__name__.upper(),
        },
    )


# ── Startup: pre-warm vector stores ──────────────────────────────────────────

@app.on_event("startup")
async def prewarm_vector_stores():
    """Pre-warm all vector store collections once at server startup.
    This ensures QdrantClient and the embedding model are only ever
    created once, not re-initialised on every incoming request.

    Each collection is attempted independently so a single failure does
    not abort the entire startup sequence.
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

    failed: list[str] = []
    for name in collections:
        try:
            get_vector_store(name)
            logger.debug("Pre-warmed collection '%s' ✓", name)
        except VectorStoreError as exc:
            logger.error(
                "Failed to pre-warm collection '%s': %s — continuing startup.",
                name, exc,
            )
            failed.append(name)
        except Exception as exc:
            logger.error(
                "Unexpected error pre-warming collection '%s': %s — continuing startup.",
                name, exc, exc_info=True,
            )
            failed.append(name)

    if failed:
        logger.warning(
            "Pre-warm completed with %d failed collection(s): %s. "
            "Those collections will be initialised on first use.",
            len(failed), failed,
        )
    else:
        logger.info("All %d vector stores ready.", len(collections))


# ── Request / response models ─────────────────────────────────────────────────

class ChatRequest(BaseModel):
    message: str
    session_id: str
    history: Optional[List[dict]] = []
    reasoning: Optional[bool] = False


# ── Utility ───────────────────────────────────────────────────────────────────

def Documnet_vectoring(pdf_path: str, collection_name: str) -> None:
    """Index a PDF document into the specified Qdrant collection.

    Raises:
        Exception: Propagates any error from loading/indexing so the caller
                   can decide how to handle it.
    """
    logger.info("Processing document: %s → collection: %s", pdf_path, collection_name)
    try:
        vector_store = get_vector_store(collection_name)
        documents = vector_store.load_documents(pdf_path)
        chunks = vector_store.split_documents(documents)
        logger.info("Indexing %d chunk(s) into '%s'…", len(chunks), collection_name)
        vector_store.index_documents(chunks)
        logger.info("Document vectoring complete for '%s'", pdf_path)
    except Exception as exc:
        logger.error(
            "Document vectoring failed for '%s' → '%s': %s",
            pdf_path, collection_name, exc, exc_info=True,
        )
        raise


# ── Chat setup endpoints ──────────────────────────────────────────────────────

@app.post("/api/stdchat")
async def chat_setup(request: Request, body: ChatRequest):
    """
    Standard (free / all tiers) chat setup.
    Validates the Agent JWT; reasoning is blocked for non-pro callers.
    """
    # ── JWT authentication ──────────────────────────────────────────────────
    payload = verify_agent_token(request)
    logger.info(
        "Std chat request — user=%s plan=%s session=%s",
        payload.get("userId"), payload.get("subscriptionType"), body.session_id,
    )

    # Reasoning is a pro-only feature — reject if standard tier tries to enable it
    if body.reasoning and not STD_ALLOW_REASONING:
        sub_type = payload.get("subscriptionType", "free")
        if sub_type not in ("pro-individual", "pro-team"):
            raise HTTPException(
                status_code=403,
                detail="Reasoning workflow is only available on the Pro plan.",
            )

    chat_data = body.model_dump()
    chat_data["token_limits"] = get_token_limits(payload)
    chat_data["subscription_type"] = payload.get("subscriptionType", "free")

    # ── Input length guard ───────────────────────────────────────────────────
    estimated_input_tokens = len(body.message) // 4 + 1
    max_input = chat_data["token_limits"]["max_input_tokens"]
    if estimated_input_tokens > max_input:
        logger.warning(
            "Input too long — user=%s session=%s estimated=%d max=%d",
            payload.get("userId"), body.session_id, estimated_input_tokens, max_input,
        )
        raise HTTPException(
            status_code=400,
            detail=(
                f"Message too long. Your plan allows up to {max_input} input tokens "
                f"(~{max_input * 4} characters). "
                f"Estimated: {estimated_input_tokens} tokens."
            ),
        )

    pending_chats[body.session_id] = chat_data
    logger.debug("Chat data stored for session %s", body.session_id)
    return {"status": "success", "session_id": body.session_id}


@app.post("/api/reasonorchat")
async def chat_setup_reasonor(request: Request, body: ChatRequest):
    """
    Pro-only reasoning chat setup.
    Validates the Agent JWT and enforces pro-tier subscription.
    """
    # ── JWT authentication + pro gate ──────────────────────────────────────
    payload = verify_agent_token(request)
    require_pro(payload)  # raises 403 for free tier

    logger.info(
        "Pro/reasoner chat request — user=%s plan=%s session=%s",
        payload.get("userId"), payload.get("subscriptionType"), body.session_id,
    )

    # PRO_ALLOW_REASONING is always True but kept explicit for clarity
    if not PRO_ALLOW_REASONING:
        raise HTTPException(
            status_code=403,
            detail="Reasoning workflow is currently disabled.",
        )

    chat_data = body.model_dump()
    chat_data["reasoning"] = True          # Force reasoning for this endpoint
    chat_data["token_limits"] = get_token_limits(payload)
    chat_data["subscription_type"] = payload.get("subscriptionType", "free")

    # ── Input length guard ───────────────────────────────────────────────────
    estimated_input_tokens = len(body.message) // 4 + 1
    max_input = chat_data["token_limits"]["max_input_tokens"]
    if estimated_input_tokens > max_input:
        logger.warning(
            "Input too long (reasoner) — user=%s session=%s estimated=%d max=%d",
            payload.get("userId"), body.session_id, estimated_input_tokens, max_input,
        )
        raise HTTPException(
            status_code=400,
            detail=(
                f"Message too long. Your plan allows up to {max_input} input tokens "
                f"(~{max_input * 4} characters). "
                f"Estimated: {estimated_input_tokens} tokens."
            ),
        )

    pending_chats[body.session_id] = chat_data
    logger.debug("Reasoner chat data stored for session %s", body.session_id)
    return {"status": "success", "session_id": body.session_id}


# ── Stream endpoints ──────────────────────────────────────────────────────────

@app.get("/api/chat/{session_id}/stream")
async def chat_stream_default(session_id: str):
    """Fallback unified stream endpoint."""
    return await handle_chat_stream(session_id)

@app.get("/api/chat/std/{session_id}/stream")
async def chat_stream_std(session_id: str):
    """Explicit standard stream endpoint."""
    return await handle_chat_stream(session_id, force_reasoning=False)

@app.get("/api/chat/pro/{session_id}/stream")
async def chat_stream_pro(session_id: str):
    """Explicit pro/reasoner stream endpoint."""
    return await handle_chat_stream(session_id, force_reasoning=True)


async def handle_chat_stream(session_id: str, force_reasoning: Optional[bool] = None):
    if session_id not in pending_chats:
        logger.warning("Session %s not found in pending_chats", session_id)
        async def error_gen():
            yield {
                "data": json.dumps({
                    "type": "error",
                    "content": "Session not found or expired. Please send a new message.",
                    "code": "SESSION_NOT_FOUND",
                })
            }
        return EventSourceResponse(error_gen())

    chat_data = pending_chats.pop(session_id)
    message = chat_data["message"]
    history = chat_data["history"]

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
    elif is_pro:
        selected_agent = pro_agent
        agent_label = "pro"
    else:
        selected_agent = std_agent
        agent_label = "standard"

    logger.info(
        "Using '%s' workflow for session %s (reasoning=%s, streaming)",
        agent_label, session_id, use_reasoning,
    )

    async def event_generator():
        # Unique request trace ID — appears in every log line for this stream
        request_id = str(uuid.uuid4())[:8]
        thread_id = session_id
        thread_config = {"configurable": {"thread_id": thread_id}}

        # Format messages for LangGraph
        messages = []
        if history:
            for msg in history:
                messages.append({"role": msg["role"], "content": msg["content"]})
        messages.append({"role": "user", "content": message})

        logger.info(
            "[%s] Stream starting — session=%s agent=%s history_msgs=%d",
            request_id, session_id, agent_label, len(history or []),
        )

        # Per-stream counters for the final summary log
        events_emitted = 0
        token_event_fired = False
        full_answer_captured = ""
        node_sequence: list[str] = []
        stream_start = time.monotonic()

        try:
            # Using astream with stream_mode="updates" allows us to see node transitions
            async for event in selected_agent.astream(
                {"messages": messages},
                stream_mode="updates",
                config=thread_config,
            ):
                for node_name, updates in event.items():
                    node_sequence.append(node_name)

                    # Map node names to user-friendly status updates
                    status_map = {
                        "planner": "Planning the response...",
                        "retriever": "Searching verified Sri Lankan statutes...",
                        "generator": "Synthesizing legal advice...",
                    }

                    logger.debug(
                        "[%s] Node update received — node=%s session=%s",
                        request_id, node_name, session_id,
                    )

                    if node_name in status_map:
                        yield {
                            "data": json.dumps({
                                "type": "status",
                                "content": status_map[str(node_name)],
                            })
                        }
                        events_emitted += 1

                    if node_name == "generator" and "messages" in updates:
                        last_msg = updates["messages"][-1]
                        raw_content = getattr(last_msg, "content", "")

                        logger.debug(
                            "[%s] Generator message received — raw_content_len=%d session=%s",
                            request_id, len(raw_content or ""), session_id,
                        )

                        if raw_content:
                            try:
                                # Generator stores AnswerOutput as JSON in AIMessage.content
                                answer_data = json.loads(raw_content)
                                answer_output = AnswerOutput.model_validate(answer_data)

                                full_answer_captured = answer_output.full_answer or ""
                                logger.info(
                                    "[%s] AnswerOutput parsed OK — "
                                    "confidence=%s sub_answers=%d full_answer_len=%d "
                                    "exec_summary_len=%d session=%s",
                                    request_id,
                                    answer_output.answer_confidence_overall,
                                    len(answer_output.sub_answers),
                                    len(full_answer_captured),
                                    len(answer_output.executive_summary or ""),
                                    session_id,
                                )

                                if not full_answer_captured:
                                    logger.warning(
                                        "[%s] AnswerOutput.full_answer is EMPTY — "
                                        "token event will carry empty content. session=%s",
                                        request_id, session_id,
                                    )

                                # 1. Stream the full prose answer as a token event
                                yield {
                                    "data": json.dumps({
                                        "type": "token",
                                        "content": answer_output.full_answer,
                                    })
                                }
                                events_emitted += 1
                                token_event_fired = True

                                # 2. Emit the complete structured output as a separate event
                                #    so the frontend can display citations, confidence, etc.
                                yield {
                                    "data": json.dumps({
                                        "type": "structured_output",
                                        "content": answer_data,
                                    })
                                }
                                events_emitted += 1

                            except json.JSONDecodeError as parse_err:
                                # Log raw_content so we can see what the LLM produced
                                logger.warning(
                                    "[%s] JSONDecodeError parsing generator output — "
                                    "session=%s error=%s raw_content_len=%d "
                                    "raw_content_preview=%r",
                                    request_id, session_id, parse_err,
                                    len(raw_content),
                                    raw_content[:500],
                                )
                                # Fallback: stream raw content
                                full_answer_captured = raw_content
                                yield {
                                    "data": json.dumps({
                                        "type": "token",
                                        "content": raw_content,
                                    })
                                }
                                events_emitted += 1
                                token_event_fired = True

                            except Exception as parse_err:
                                logger.warning(
                                    "[%s] Failed to validate AnswerOutput — "
                                    "session=%s exception_type=%s error=%s "
                                    "raw_content_preview=%r",
                                    request_id, session_id,
                                    type(parse_err).__name__, parse_err,
                                    raw_content[:500],
                                )
                                # Fallback: stream raw content
                                full_answer_captured = raw_content
                                yield {
                                    "data": json.dumps({
                                        "type": "token",
                                        "content": raw_content,
                                    })
                                }
                                events_emitted += 1
                                token_event_fired = True
                        else:
                            logger.error(
                                "[%s] Generator node update has EMPTY raw_content — "
                                "no token event will fire. session=%s updates_keys=%s",
                                request_id, session_id, list(updates.keys()),
                            )

            elapsed_ms = (time.monotonic() - stream_start) * 1000
            logger.info(
                "[%s] Stream complete — session=%s agent=%s "
                "node_sequence=%s events_emitted=%d token_fired=%s "
                "full_answer_len=%d elapsed=%.1fms",
                request_id, session_id, agent_label,
                node_sequence, events_emitted, token_event_fired,
                len(full_answer_captured), elapsed_ms,
            )

            yield {"data": json.dumps({"type": "done"})}
            events_emitted += 1

        except LawAgentError as exc:
            elapsed_ms = (time.monotonic() - stream_start) * 1000
            logger.error(
                "[%s] LawAgentError in stream — session=%s elapsed=%.1fms error=%s",
                request_id, session_id, elapsed_ms, exc, exc_info=True,
            )
            yield {
                "data": json.dumps({
                    "type": "error",
                    "content": str(exc),
                    "code": type(exc).__name__.upper(),
                })
            }
        except Exception as exc:
            elapsed_ms = (time.monotonic() - stream_start) * 1000
            logger.error(
                "[%s] Unexpected error in stream — session=%s elapsed=%.1fms "
                "exception_type=%s error=%s",
                request_id, session_id, elapsed_ms,
                type(exc).__name__, exc, exc_info=True,
            )
            yield {
                "data": json.dumps({
                    "type": "error",
                    "content": "An unexpected error occurred while generating the response. Please try again.",
                    "code": "STREAM_ERROR",
                })
            }

    return EventSourceResponse(event_generator())


# ── Health check ──────────────────────────────────────────────────────────────

@app.get("/health")
async def health_check():
    return {"status": "ok"}


if __name__ == "__main__":
    import uvicorn
    logger.info("Starting LawAI API server...")
    uvicorn.run(app, host="0.0.0.0", port=8000)
