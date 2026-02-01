#!/bin/bash
# Clean stale state from Paradise City
# Archives old data before removing

set -e

PARADISE_DATA="$HOME/.autonomous/paradise-city"
FACTORY_DATA="$HOME/.autonomous/factory"
ARCHIVE_DIR="$PARADISE_DATA/archive/$(date +%Y%m%d-%H%M%S)"

echo "=== Paradise City State Cleanup ==="
echo "Archive directory: $ARCHIVE_DIR"

# Create archive directory
mkdir -p "$ARCHIVE_DIR"/{postal,factory}

# 1. Archive and clear postal inboxes
echo ""
echo "--- Postal Inboxes ---"
for building in controltower factory kitchen repairshop library rnd testtrack; do
    inbox="$PARADISE_DATA/postal/inbox/$building"
    if [ -d "$inbox" ]; then
        count=$(ls -1 "$inbox"/*.json 2>/dev/null | wc -l | tr -d ' ')
        if [ "$count" -gt 0 ]; then
            echo "$building: archiving $count files"
            mkdir -p "$ARCHIVE_DIR/postal/$building"
            mv "$inbox"/*.json "$ARCHIVE_DIR/postal/$building/" 2>/dev/null || true
        fi
    fi
done

# 2. Archive and clear active tickets
echo ""
echo "--- Factory Tickets ---"
active_dir="$FACTORY_DATA/tickets/active"
if [ -d "$active_dir" ]; then
    count=$(ls -1 "$active_dir"/*.json 2>/dev/null | wc -l | tr -d ' ')
    if [ "$count" -gt 0 ]; then
        echo "active: archiving $count tickets"
        mkdir -p "$ARCHIVE_DIR/factory/active"
        mv "$active_dir"/*.json "$ARCHIVE_DIR/factory/active/" 2>/dev/null || true
    fi
fi

# 3. Archive suspended tickets
suspended_dir="$FACTORY_DATA/tickets/suspended"
if [ -d "$suspended_dir" ]; then
    count=$(ls -1 "$suspended_dir"/*.json 2>/dev/null | wc -l | tr -d ' ')
    if [ "$count" -gt 0 ]; then
        echo "suspended: archiving $count tickets"
        mkdir -p "$ARCHIVE_DIR/factory/suspended"
        mv "$suspended_dir"/*.json "$ARCHIVE_DIR/factory/suspended/" 2>/dev/null || true
    fi
fi

# 4. Clear Grid event logs older than today
echo ""
echo "--- Grid Events ---"
grid_dir="$PARADISE_DATA/controltower/grid"
if [ -d "$grid_dir" ]; then
    today=$(date +%Y-%m-%d)
    for f in "$grid_dir"/events-*.jsonl; do
        if [ -f "$f" ]; then
            basename=$(basename "$f")
            if [[ "$basename" != "events-$today.jsonl" ]]; then
                echo "archiving $basename"
                mkdir -p "$ARCHIVE_DIR/grid"
                mv "$f" "$ARCHIVE_DIR/grid/" 2>/dev/null || true
            fi
        fi
    done
fi

echo ""
echo "=== Cleanup Complete ==="
echo "Archived to: $ARCHIVE_DIR"

# Show what's left
echo ""
echo "--- Remaining State ---"
echo "Postal inboxes:"
for dir in "$PARADISE_DATA"/postal/inbox/*/; do
    count=$(ls -1 "$dir"*.json 2>/dev/null | wc -l | tr -d ' ')
    if [ "$count" -gt 0 ]; then
        echo "  $(basename "$dir"): $count"
    fi
done

echo "Factory tickets:"
for dir in "$FACTORY_DATA"/tickets/*/; do
    count=$(ls -1 "$dir"*.json 2>/dev/null | wc -l | tr -d ' ')
    echo "  $(basename "$dir"): $count"
done
