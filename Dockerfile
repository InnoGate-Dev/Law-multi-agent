# ── Stage 1: Build dependencies with uv ───────────────────────────────────────
FROM python:3.13-slim AS builder

# Install uv (fast Python package manager)
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /usr/local/bin/

WORKDIR /app

# Copy dependency manifests first (cache layer)
COPY pyproject.toml uv.lock ./

# Install dependencies into a virtual env inside /app/.venv
# --frozen keeps the exact versions from uv.lock
# --no-install-project skips installing the project itself (done next)
RUN uv sync --frozen --no-install-project --no-dev

# Copy the full source
COPY . .

# Install the project itself
RUN uv sync --frozen --no-dev

# ── Stage 2: Lean runtime image ────────────────────────────────────────────────
FROM python:3.13-slim AS runner

WORKDIR /app

# Create a non-root user for security
RUN addgroup --system --gid 1001 appgroup && \
    adduser  --system --uid 1001 --ingroup appgroup appuser

# Copy the virtual env and source from the builder
COPY --from=builder /app/.venv  /app/.venv
COPY --from=builder /app        /app

# Make venv binaries available on PATH
ENV PATH="/app/.venv/bin:$PATH"
ENV PYTHONUNBUFFERED=1
ENV PYTHONDONTWRITEBYTECODE=1

# Ensure the data directory exists (PDF files can be mounted here)
RUN mkdir -p /app/data /app/logs && \
    chown -R appuser:appgroup /app

USER appuser

EXPOSE 8000

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]