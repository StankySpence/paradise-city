#!/bin/bash
# Start the OpenClaw Mayor in the Jail
set -e

cd "$(dirname "$0")/.."

echo "Starting OpenClaw Mayor..."

# Load secrets
source ~/.secrets/MASTER_KEYS.env

# Ensure suggestions API is running
if ! curl -s http://localhost:8100/health > /dev/null 2>&1; then
    echo "Starting Suggestions API first..."
    scripts/run-suggestions-api.sh &
    sleep 3
fi

# Build and start OpenClaw container
cd jail/containers/openclaw

docker-compose build
docker-compose up -d

echo "OpenClaw Mayor started. Checking status..."
sleep 5

docker logs openclaw-mayor --tail 20

echo ""
echo "Mayor is running. Monitor with: docker logs -f openclaw-mayor"
