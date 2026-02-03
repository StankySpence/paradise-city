# OpenClaw Mayor - Isolated Container
FROM python:3.12-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Install OpenClaw and dependencies
RUN pip install --no-cache-dir \
    cerebras-cloud-sdk \
    httpx \
    pydantic \
    slack-bolt \
    slack-sdk

# Create non-root user for security
RUN useradd -m -s /bin/bash mayor
USER mayor

# Copy mayor code
COPY --chown=mayor:mayor mayor/ /app/mayor/
COPY --chown=mayor:mayor system_prompt.txt /app/

ENTRYPOINT ["python", "-m", "mayor.main"]
