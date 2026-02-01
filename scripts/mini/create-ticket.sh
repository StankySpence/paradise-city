#!/bin/bash
# Create a ticket for Paradise City daemon to process
# Usage: ./create-ticket.sh "task description" [priority]

set -e

TICKET_DIR="$HOME/.autonomous/factory/tickets/pending"
mkdir -p "$TICKET_DIR"

description="$1"
priority="${2:-P2}"  # Default priority P2

if [[ -z "$description" ]]; then
    echo "Usage: $0 \"task description\" [priority: P0|P1|P2|P3]"
    echo ""
    echo "Examples:"
    echo "  $0 \"Add error handling to weather bot\""
    echo "  $0 \"Fix critical bug in trading logic\" P0"
    echo "  $0 \"Refactor reddit intel module\" P3"
    exit 1
fi

# Generate ticket ID
timestamp=$(date +%Y%m%d%H%M%S)
ticket_id="TKT-${timestamp}"
ticket_file="${TICKET_DIR}/${ticket_id}.json"

# Create ticket JSON
cat > "$ticket_file" << EOF
{
    "id": "$ticket_id",
    "description": "$description",
    "priority": "$priority",
    "status": "pending",
    "created_at": "$(date -u +%Y-%m-%dT%H:%M:%SZ)",
    "created_by": "laptop",
    "assigned_to": null,
    "building": null,
    "metadata": {
        "source": "manual",
        "origin": "laptop"
    }
}
EOF

echo "Created ticket: $ticket_id"
echo "File: $ticket_file"
echo ""
echo "Contents:"
cat "$ticket_file"
echo ""
echo "Next: git add, commit, push to deploy to Mini"
