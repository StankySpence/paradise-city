#!/usr/bin/env python3
"""
Memory Building Cartographer

Generates ASCII maps of the Memory building structure.

Usage:
    python memory/cartographer.py
"""

from memory.memory import CogneeMemory


def generate_map() -> str:
    """Generate ASCII map of the Memory building."""
    # Get current stats
    try:
        memory = CogneeMemory()
        stats = memory.stats()
        total = stats.get("total_memories", 0)
        sources = stats.get("sources", {})
        avg_quality = stats.get("avg_quality", 0)
    except Exception:
        total = 0
        sources = {}
        avg_quality = 0

    # Format sources list
    source_lines = []
    for source, count in sorted(sources.items(), key=lambda x: -x[1]):
        source_lines.append(f"│  • {source}: {count}")
    if not source_lines:
        source_lines = ["│  (no sources yet)"]

    # Pad to consistent width
    sources_block = "\n".join(line.ljust(38) + "│" for line in source_lines[:5])

    map_art = f"""
┌──────────────────────────────────────┐
│          MEMORY BUILDING             │
│     Cognee-Powered Knowledge Hub     │
├──────────────────────────────────────┤
│                                      │
│   ┌────────────────────────────┐     │
│   │      CACHE STORAGE         │     │
│   │  ┌──────┐ ┌──────┐ ┌─────┐ │     │
│   │  │Recent│ │Search│ │Stats│ │     │
│   │  │ {total:^4} │ │ idx  │ │ Q:{avg_quality:.1f}│ │     │
│   │  └──────┘ └──────┘ └─────┘ │     │
│   └────────────────────────────┘     │
│                                      │
│   ┌────────────────────────────┐     │
│   │     COGNEE ENGINE          │     │
│   │  ┌──────────────────────┐  │     │
│   │  │  Graph + Vector RAG  │  │     │
│   │  │  (Ollama local-first)│  │     │
│   │  └──────────────────────┘  │     │
│   └────────────────────────────┘     │
│                                      │
├──────────────────────────────────────┤
│  Sources:                            │
{sources_block}
├──────────────────────────────────────┤
│  Integrations:                       │
│  ← Infrastructure.Briefing           │
│  ← Factory.Outcomes                  │
│  → All Buildings (search)            │
└──────────────────────────────────────┘

Commands:
  python -m memory.cli recent   - Show recent memories
  python -m memory.cli search X - Find memories
  python -m memory.cli stats    - Show statistics
  python -m memory.cli add "X"  - Add new memory
"""
    return map_art


def main():
    print(generate_map())


if __name__ == "__main__":
    main()
