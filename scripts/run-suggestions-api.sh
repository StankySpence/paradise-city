#!/bin/bash
# Run the Suggestions API for OpenClaw Mayor integration
set -e

cd "$(dirname "$0")/.."

# Load secrets
if [ -f ~/.secrets/MASTER_KEYS.env ]; then
    source ~/.secrets/MASTER_KEYS.env
fi

# Generate secret if not exists
if [ -z "$OPENCLAW_SUGGESTIONS_SECRET" ]; then
    OPENCLAW_SUGGESTIONS_SECRET=$(openssl rand -hex 32)
    echo "export OPENCLAW_SUGGESTIONS_SECRET='$OPENCLAW_SUGGESTIONS_SECRET'" >> ~/.secrets/MASTER_KEYS.env
    echo "Generated new OPENCLAW_SUGGESTIONS_SECRET"
    export OPENCLAW_SUGGESTIONS_SECRET
fi

echo "Starting Suggestions API on localhost:8100..."

PYTHONPATH=. uvicorn controltower.suggestions_api:app \
    --host 127.0.0.1 \
    --port 8100 \
    --log-level info
