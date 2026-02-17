"""
Art Studio — Render beautiful diagrams.

CLI and programmatic API. Outputs Mermaid (for GitHub, Notion, etc.) or ASCII.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Literal

from artstudio.diagrams import (
    building_connections_mermaid,
    city_map_ascii,
    city_map_mermaid,
    port_routing_mermaid,
    self_improvement_ascii,
    self_improvement_mermaid,
)


def render(
    diagram: Literal["city-map", "self-improvement", "port-routing", "building-connections"],
    fmt: Literal["mermaid", "ascii"] = "mermaid",
) -> str:
    """Render a predefined diagram. Returns Mermaid or ASCII string."""
    gens = {
        "city-map": (city_map_mermaid, city_map_ascii),
        "self-improvement": (self_improvement_mermaid, self_improvement_ascii),
        "port-routing": (port_routing_mermaid, lambda: ""),
        "building-connections": (building_connections_mermaid, lambda: ""),
    }
    mermaid_fn, ascii_fn = gens.get(diagram, (lambda: "", lambda: ""))
    if fmt == "mermaid":
        return mermaid_fn()
    out = ascii_fn()
    if not out and fmt == "ascii":
        return mermaid_fn()  # fallback to mermaid if no ASCII
    return out


def mermaid_fence(s: str) -> str:
    """Wrap Mermaid in a markdown code fence."""
    return "```mermaid\n" + s.strip() + "\n```"


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Art Studio — Beautiful diagrams for Paradise City",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python -m artstudio city-map --format mermaid
  python -m artstudio self-improvement --format ascii
  python -m artstudio city-map --format mermaid --fence -o docs/city-map.md
        """,
    )
    parser.add_argument(
        "diagram",
        choices=["city-map", "self-improvement", "port-routing", "building-connections"],
        help="Diagram to render",
    )
    parser.add_argument(
        "--format",
        "-f",
        choices=["mermaid", "ascii"],
        default="mermaid",
        help="Output format",
    )
    parser.add_argument(
        "--fence",
        action="store_true",
        help="Wrap Mermaid in ```mermaid ... ```",
    )
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        help="Write to file instead of stdout",
    )
    args = parser.parse_args()

    out = render(args.diagram, args.format)
    if args.format == "mermaid" and args.fence:
        out = mermaid_fence(out)

    if args.output:
        args.output.write_text(out, encoding="utf-8")
        print(f"Wrote {args.output}", file=sys.stderr)
    else:
        print(out)


if __name__ == "__main__":
    main()
