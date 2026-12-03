FROM python:3.11-slim

LABEL maintainer="GOPIREDDY SAKETH REDDY"
LABEL description="High-Precision Bond Pricing Engine — VIT × Yubi Engineering Campus Challenge"

# System dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Copy dependency spec first for layer caching
COPY pyproject.toml .
RUN pip install --no-cache-dir -e ".[test]"

# Copy application source
COPY src/ ./src/
COPY tests/ ./tests/
COPY benchmarks/ ./benchmarks/
COPY data/ ./data/
COPY scripts/ ./scripts/

# Run tests to verify image correctness
RUN python -m pytest tests/ -v --tb=short -q

# Run demo on startup, then start API
CMD ["sh", "-c", "python scripts/run_demo.py && uvicorn src.api.main:app --host 0.0.0.0 --port 8000"]

EXPOSE 8000
