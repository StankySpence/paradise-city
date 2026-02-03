"""
Trace exporter for Paradise City observability.

Exports spans to JSONL files for analysis and debugging.
"""

import json
from datetime import datetime
from pathlib import Path
from typing import List, Optional

from .tracer import Span


class TraceExporter:
    """Export spans to JSONL files for persistence and analysis."""

    def __init__(self, output_dir: str = "~/.autonomous/paradise-city/traces"):
        """
        Initialize the trace exporter.

        Args:
            output_dir: Directory to store trace files
        """
        self.output_dir = Path(output_dir).expanduser()
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def export(self, spans: List[Span], trace_name: str = "trace") -> Path:
        """
        Export a list of spans to a timestamped JSONL file.

        Args:
            spans: List of Span objects to export
            trace_name: Name prefix for the trace file

        Returns:
            Path to the created file
        """
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{timestamp}_{trace_name}.jsonl"
        filepath = self.output_dir / filename

        with open(filepath, "w") as f:
            for span in spans:
                f.write(json.dumps(span.to_dict()) + "\n")

        return filepath

    def export_single(self, span: Span) -> None:
        """
        Append a single span to today's rolling trace file.

        Args:
            span: Span object to append
        """
        today = datetime.now().strftime("%Y-%m-%d")
        filepath = self.output_dir / f"{today}.jsonl"

        with open(filepath, "a") as f:
            f.write(json.dumps(span.to_dict()) + "\n")

    def get_trace_files(self, pattern: str = "*.jsonl") -> List[Path]:
        """
        Get all trace files matching a pattern.

        Args:
            pattern: Glob pattern for matching files

        Returns:
            List of matching file paths
        """
        return sorted(self.output_dir.glob(pattern))

    def read_trace(self, filepath: Path) -> List[dict]:
        """
        Read spans from a trace file.

        Args:
            filepath: Path to the JSONL trace file

        Returns:
            List of span dictionaries
        """
        spans = []
        with open(filepath, "r") as f:
            for line in f:
                if line.strip():
                    spans.append(json.loads(line))
        return spans

    def cleanup_old_traces(self, days: int = 7) -> int:
        """
        Remove trace files older than specified days.

        Args:
            days: Number of days to retain traces

        Returns:
            Number of files removed
        """
        import time
        cutoff = time.time() - (days * 86400)
        removed = 0

        for filepath in self.get_trace_files():
            if filepath.stat().st_mtime < cutoff:
                filepath.unlink()
                removed += 1

        return removed
