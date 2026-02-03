#!/bin/bash
# Check OpenClaw Mayor status
set -e

cd "$(dirname "$0")/.."

echo "=== OpenClaw Mayor Status ==="
echo ""

# Container status
echo "Container:"
docker ps --filter "name=openclaw-mayor" --format "table {{.Names}}\t{{.Status}}\t{{.Ports}}"

echo ""
echo "Trust Status:"
curl -s http://localhost:8100/trust 2>/dev/null | python3 -m json.tool || echo "Suggestions API not reachable"

echo ""
echo "Recent Logs:"
docker logs openclaw-mayor --tail 10 2>/dev/null || echo "Container not running"
