import uuid
import json
import asyncio
from typing import List, Optional, Dict
from fastapi import FastAPI, Request, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from sse_starlette.sse import EventSourceResponse

from config import config
from core.logger import get_logger
from agent.graph import supervisor_agent
from vectoring import VectorStore

logger = get_logger(__name__)

app = FastAPI(title="LawAI API")

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# In-memory store for pending chats
pending_chats: Dict[str, dict] = {}

class ChatRequest(BaseModel):
    message: str
    session_id: str
    history: Optional[List[dict]] = []
    reasoning: Optional[bool] = False

def Documnet_vectoring(pdf_path: str, collection_name: str):
    logger.info("Processing document: %s → collection: %s", pdf_path, collection_name)
    vector_store = VectorStore(collection_name=collection_name)
    documents = vector_store.load_documents(pdf_path)
    chunks = vector_store.split_documents(documents)
    logger.info("Indexing %d chunk(s) into '%s'…", len(chunks), collection_name)
    vector_store.index_documents(chunks, collection_name)
    logger.info("Document vectoring complete for '%s'", pdf_path)

@app.post("/api/chat")
async def chat_setup(request: ChatRequest):
    logger.info("Received chat request for session: %s", request.session_id)
    pending_chats[request.session_id] = request.model_dump()
    return {"status": "success", "session_id": request.session_id}

@app.get("/api/chat/{session_id}/stream")
async def chat_stream(session_id: str):
    if session_id not in pending_chats:
        logger.warning("Session %s not found in pending_chats", session_id)
        # We don't raise 404 here because it's an SSE stream, 
        # but we could return an error message in the stream.
        async def error_gen():
            yield {"data": json.dumps({"type": "error", "content": "Session not found"})}
        return EventSourceResponse(error_gen())
    
    chat_data = pending_chats.pop(session_id)
    message = chat_data["message"]
    history = chat_data["history"]
    
    async def event_generator():
        thread_id = session_id
        thread_config = {"configurable": {"thread_id": thread_id}}
        
        # Format messages for LangGraph
        messages = []
        if history:
            for msg in history:
                messages.append({"role": msg["role"], "content": msg["content"]})
        
        messages.append({"role": "user", "content": message})
        
        try:
            logger.info("Starting stream for session %s", session_id)
            
            # Using astream with stream_mode="updates" allows us to see node transitions
            async for event in supervisor_agent.astream(
                {"messages": messages},
                stream_mode="updates",
                config=thread_config
            ):
                for node_name, updates in event.items():
                    # Map node names to user-friendly status updates
                    status_map = {
                        "planner": "Planning the response...",
                        "retriever": "Searching verified Sri Lankan statutes...",
                        "generator": "Synthesizing legal advice..."
                    }
                    
                    if node_name in status_map:
                        yield {
                            "data": json.dumps({
                                "type": "status", 
                                "content": status_map[str(node_name)]
                            })
                        }
                    
                    # If this is the generator node, we might want to stream the content
                    # Note: currently the nodes themselves are synchronous, so they return full content.
                    # In a fully streaming setup, nodes would yield tokens.
                    if node_name == "generator" and "messages" in updates:
                        last_msg = updates["messages"][-1]
                        content = getattr(last_msg, "content", "")
                        if content:
                            yield {
                                "data": json.dumps({
                                    "type": "token", 
                                    "content": content
                                })
                            }

            # Explicitly signal completion to help frontend state management
            yield {
                "data": json.dumps({"type": "done"})
            }
            logger.info("Stream complete for session %s", session_id)
                    
        except Exception as e:
            logger.error("Error in event_generator for session %s: %s", session_id, e, exc_info=True)
            yield {
                "data": json.dumps({"type": "error", "content": str(e)})
            }

    return EventSourceResponse(event_generator())

@app.get("/health")
async def health_check():
    return {"status": "ok"}

if __name__ == "__main__":
    import uvicorn
    logger.info("Starting LawAI API server...")
    uvicorn.run(app, host="0.0.0.0", port=8000)
