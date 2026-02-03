#!/bin/bash
# Profile OpenClaw Mayor resource usage
set -e

echo "=== OpenClaw Mayor Resource Profile ==="
echo ""

# Container stats
echo "Resource Usage:"
docker stats openclaw-mayor --no-stream --format "table {{.Name}}\t{{.CPUPerc}}\t{{.MemUsage}}\t{{.NetIO}}\t{{.BlockIO}}"

echo ""
echo "Network Connections:"
docker exec openclaw-mayor ss -tuln 2>/dev/null || docker exec openclaw-mayor netstat -tuln 2>/dev/null || echo "Unable to check network"

echo ""
echo "Process List:"
docker exec openclaw-mayor ps aux 2>/dev/null || echo "Unable to list processes"
