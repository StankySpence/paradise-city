#!/bin/bash
# Emergency quarantine the OpenClaw Mayor
set -e

REASON="${1:-manual_quarantine}"

cd "$(dirname "$0")/.."

echo "QUARANTINING OpenClaw Mayor..."
echo "Reason: $REASON"

# Stop container immediately
docker kill openclaw-mayor 2>/dev/null || true

# Mark as quarantined
mkdir -p ~/.autonomous/jail/quarantine
echo "$REASON" > ~/.autonomous/jail/quarantine/openclaw-mayor
date >> ~/.autonomous/jail/quarantine/openclaw-mayor

# Demote trust
curl -s -X POST "http://localhost:8100/demote?reason=$REASON" 2>/dev/null || true

echo ""
echo "Mayor QUARANTINED. Manual release required."
echo "To release: rm ~/.autonomous/jail/quarantine/openclaw-mayor && scripts/start-mayor.sh"
