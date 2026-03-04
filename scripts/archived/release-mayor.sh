#!/bin/bash
# Release OpenClaw Mayor from quarantine
set -e

cd "$(dirname "$0")/.."

QUARANTINE_FILE=~/.autonomous/jail/quarantine/openclaw-mayor

if [ -f "$QUARANTINE_FILE" ]; then
    echo "Previous quarantine reason:"
    cat "$QUARANTINE_FILE"
    echo ""

    read -p "Are you sure you want to release the Mayor? (yes/no): " confirm
    if [ "$confirm" != "yes" ]; then
        echo "Aborted."
        exit 1
    fi

    rm "$QUARANTINE_FILE"
    echo "Quarantine lifted."
else
    echo "Mayor is not quarantined."
fi

echo ""
echo "Starting Mayor..."
scripts/start-mayor.sh
