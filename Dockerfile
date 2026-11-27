# Python 3.13 slim image, same Python version as local development (.python-version)
FROM python:3.13-slim

# uv binary, pinned to the same version used locally
COPY --from=ghcr.io/astral-sh/uv:0.13.10 /uv /usr/local/bin/uv

# Set working directory
WORKDIR /app

# Install system security updates and essential tools
RUN apt-get update && \
    apt-get upgrade -y && \
    apt-get install -y --no-install-recommends \
        ca-certificates \
        curl \
        && \
    apt-get clean && \
    rm -rf /var/lib/apt/lists/*

# Create a non-root user for security
RUN useradd --create-home --shell /bin/bash --uid 1000 app

# uv settings:
# - compile .pyc at build time so cold starts are faster
# - use the image's Python, never download another one
ENV UV_COMPILE_BYTECODE=1 \
    UV_PYTHON_DOWNLOADS=never

# Copy only the dependency files first, so this layer is cached
# and rebuilt only when dependencies change (not on every code change)
COPY pyproject.toml uv.lock .python-version ./

# Install the exact versions from uv.lock into /app/.venv
# --frozen: fail if uv.lock is out of date instead of re-resolving
# --no-dev: skip development-only dependencies (e.g. pytest)
# --no-install-project: install dependencies only, the code is copied below
# --no-cache: keep the image small
RUN uv sync --frozen --no-dev --no-install-project --no-cache

# Use the virtual environment's python/uvicorn by default
ENV PATH="/app/.venv/bin:$PATH"

# Copy application code and set proper ownership
COPY --chown=app:app . .

# Switch to non-root user for security
USER app

# Expose port 8080 (Cloud Run default)
EXPOSE 8080

# Set environment variables
ENV PYTHONPATH=/app
ENV PORT=8080
ENV PYTHONUNBUFFERED=1

# Add health check for better monitoring (simplified for Cloud Run)
HEALTHCHECK --interval=30s --timeout=10s --start-period=10s --retries=3 \
    CMD curl -f http://localhost:8080/api/health || exit 1

# Run the application
CMD ["uvicorn", "src.main:app", "--host", "0.0.0.0", "--port", "8080", "--workers", "1"]
