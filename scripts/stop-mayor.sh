#!/bin/bash
# Stop the OpenClaw Mayor
set -e

cd "$(dirname "$0")/.."

echo "Stopping OpenClaw Mayor..."

cd jail/containers/openclaw

docker-compose down

echo "Mayor stopped."
