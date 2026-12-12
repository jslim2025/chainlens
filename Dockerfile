FROM python:3.12-slim

# uv binary, pinned to the version used locally
COPY --from=ghcr.io/astral-sh/uv:0.11.21 /uv /usr/local/bin/uv

WORKDIR /app

# Install dependencies first (cached layer: only rebuilt when the lockfile changes)
COPY pyproject.toml uv.lock README.md ./
RUN uv sync --frozen --no-install-project

# Then the project itself
COPY src ./src
RUN uv sync --frozen

EXPOSE 8501
CMD ["uv", "run", "--frozen", "streamlit", "run", "src/chainlens/dashboard.py", \
     "--server.address=0.0.0.0", "--server.port=8501", "--server.headless=true", "--browser.gatherUsageStats=false"]
