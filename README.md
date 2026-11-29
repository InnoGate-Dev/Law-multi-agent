# Law AI

Law AI is an agentic RAG API for answering questions about Sri Lankan law. It uses LangGraph to plan queries, retrieve relevant passages from law-specific Qdrant collections, and generate cited, Markdown-formatted answers.

The repository currently includes source material for the Constitution, criminal procedure, civil procedure, penal code, evidence ordinance, Muslim law, Thesawalamai law, Kandyan law, and Roman-Dutch law.

## Features

- FastAPI API with Server-Sent Events (SSE) streaming
- LangGraph workflows with planner, retriever, and generator stages
- Nine domain-specific legal retrieval tools backed by Qdrant
- Standard, Pro, and Pro reasoning workflows
- JWT authentication and subscription-tier token limits
- LangSmith tracing and structured application logging
- PDF loading, text splitting, and server-side Qdrant embedding
- Docker support and pre-warming of vector collections at startup

## Tech Stack

- Python 3.13+
- FastAPI and Uvicorn
- LangGraph and LangChain
- DeepSeek models through `langchain-deepseek`
- Qdrant Cloud or a local Qdrant instance
- PyPDF and LangChain text splitters
- LangSmith for observability
- PyJWT for shared-agent authentication
- `uv` for dependency management

## Project Structure

```text
agent/          LangGraph nodes and compiled standard/Pro/reasoner graphs
data/           Bundled Sri Lankan law PDF sources
config/         Environment-backed application configuration
core/           LLM setup, JWT auth, logging, tracing, and completion guards
prompt/         Planner, retrieval, and answer prompts
response/       Pydantic response models
tool/           Legal-domain retrieval tools
main.py         FastAPI application and SSE chat endpoints
vectoring.py    PDF indexing and Qdrant search implementation
index_all.py    Utility for indexing all or selected law PDFs
test/           Connection and stream test utilities
Dockerfile      Two-stage, non-root Docker runtime
```

## How It Works

1. `POST /api/stdchat` authenticates the bearer JWT and queues a chat request.
2. `GET /api/chat/{session_id}/stream` or `GET /api/chat/std/{session_id}/stream` opens the SSE response.
3. The LangGraph workflow:
   - creates a legal response plan;
   - selects one or more domain retrieval tools;
   - searches matching Qdrant collections;
   - generates a Markdown answer with source references.
4. Stream events are emitted as `status`, `token`, `done`, or `error` payloads.

## Prerequisites

- Python 3.13 or newer
- [`uv`](https://docs.astral.sh/uv/)
- A Qdrant URL, local or hosted
- A DeepSeek API key
- An `AGENT_JWT_SECRET` shared with the service that issues tokens
- Optional LangSmith credentials for tracing

## Local Setup

```bash
cp .env.example .env
uv sync
```

Edit `.env` and provide at minimum:

```dotenv
DEEPSEEK_API_KEY=your_deepseek_api_key
AGENT_JWT_SECRET=your_shared_jwt_secret
QDRANT_URL=http://localhost:6333
QDRANT_API_KEY=
```

Start a local Qdrant service if one is not already running:

```bash
docker run -d --name qdrant -p 6333:6333 qdrant/qdrant:latest
```

Index the bundled PDFs:

```bash
python index_all.py
```

Index a single collection:

```bash
python index_all.py constitution
python index_all.py criminal
```

Re-index existing collections:

```bash
python index_all.py --force
python index_all.py constitution --force
```

Start the API:

```bash
uv run uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

The API will be available at `http://localhost:8000`. Interactive documentation is available at:

- Swagger UI: `http://localhost:8000/docs`
- OpenAPI JSON: `http://localhost:8000/openapi.json`
- Health check: `http://localhost:8000/health`

## Docker

Build and run the API image:

```bash
docker build -t law-ai .
docker run --env-file .env -p 8000:8000 law-ai
```

The container runs Uvicorn on port `8000` as a non-root user.

## API Usage

Create a chat session with a JWT in the `Authorization` header:

```bash
curl -X POST http://localhost:8000/api/stdchat \
  -H "Authorization: Bearer $AGENT_JWT" \
  -H "Content-Type: application/json" \
  -d '{
    "message": "What protections does the Constitution provide for fundamental rights?",
    "session_id": "test-session-1",
    "history": [],
    "reasoning": false
  }'
```

Open the SSE stream:

```bash
curl -N http://localhost:8000/api/chat/std/test-session-1/stream
```

The stream emits SSE payloads such as:

```json
{"type":"status","content":"Planning the response..."}
{"type":"status","content":"Searching verified Sri Lankan statutes..."}
{"type":"token","content":"## Summary..."}
{"type":"done"}
```

Stop an active stream:

```bash
curl -X POST http://localhost:8000/api/chat/test-session-1/stop
```

## Authentication

Chat setup endpoints require an HS256 JWT with these claims:

```json
{
  "userId": "123",
  "subscriptionType": "free",
  "exp": 1780000000
}
```

Supported subscription types are:

- `free`
- `pro-individual`
- `pro-team`

The `AGENT_JWT_SECRET` environment variable must match the secret used to sign the incoming token.

## Configuration

Important environment variables are documented in `.env.example`.

### Qdrant

| Variable | Description |
|---|---|
| `QDRANT_URL` | Qdrant HTTP endpoint |
| `QDRANT_API_KEY` | Optional Qdrant API key |
| `VECTOR_SIZE` | Embedding dimension; default is `384` |
| `CHUNK_SIZE` | PDF chunk size |
| `CHUNK_OVERLAP` | Overlap between chunks |

### Models and tracing

| Variable | Description |
|---|---|
| `DEEPSEEK_API_KEY` | DeepSeek API credential |
| `MODEL_NAME` | Configured model name value |
| `LANGSMITH_TRACING` | Enable LangSmith tracing |
| `LANGSMITH_API_KEY` | LangSmith API credential |
| `LANGSMITH_PROJECT` | LangSmith project name |

### Plan limits

| Variable group | Purpose |
|---|---|
| `MAX_FREE_*` | Free-plan input and output limits |
| `MAX_PRO_*` | Pro-plan input and output limits |
| `MAX_REASONING_*` | Reasoning workflow limits |

## Tests and Diagnostics

Test Qdrant connectivity and vector search:

```bash
python test/test_qdrent_cloud.py
```

Check model configuration:

```bash
python list_models.py
python inspect_langgraph.py
```

Additional utility scripts include:

- `check_dim.py` and `check_params.py` for configuration diagnostics
- `drop_collections.py` for removing collections
- `test/test_embed.py` for embedding checks
- `test/test_models.py` for model checks
- `test/test_stream.py` as a stream test placeholder

## Legal Disclaimer

This project provides general information generated from indexed legal documents. It is not legal advice and should not replace advice from a qualified Sri Lankan legal professional. Verify important answers against current, official legal sources.
