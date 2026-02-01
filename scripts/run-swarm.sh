#!/bin/bash
# Swarm Engine Wrapper
# Sets PYTHONPATH correctly for running as script

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"

export PYTHONPATH="$PROJECT_ROOT:$PYTHONPATH"

exec python -m immigration.swarm_engine "$@"
