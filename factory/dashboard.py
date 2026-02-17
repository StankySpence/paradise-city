#!/usr/bin/env python3
"""
Factory Status Dashboard

Live terminal UI showing:
- Active/pending/blocked ticket counts
- Station workloads
- Threshold violations
- Pass queue depth
- Recent completions/failures

Usage:
    python dashboard.py           # Interactive mode
    python dashboard.py --once    # Single snapshot
    python dashboard.py --json    # JSON output for scripting
"""

import curses
import json
import time
from datetime import datetime
from pathlib import Path

# Paths
FACTORY_ROOT = Path.home() / ".autonomous" / "factory"
TICKETS_DIR = FACTORY_ROOT / "tickets"
PASSES_DIR = FACTORY_ROOT / "passes"
PLATES_DIR = FACTORY_ROOT / "plates"
HEALTH_DIR = FACTORY_ROOT / "health"
CONFIG_DIR = FACTORY_ROOT / "config"


def get_tickets_by_status() -> dict:
    """Count tickets by status."""
    counts = {"pending": 0, "active": 0, "blocked": 0}
    tickets = {"pending": [], "active": [], "blocked": []}

    for status in counts.keys():
        dir_path = TICKETS_DIR / status
        if dir_path.exists():
            for f in dir_path.glob("*.json"):
                counts[status] += 1
                try:
                    data = json.loads(f.read_text())
                    tickets[status].append(data)
                except:
                    pass

    return {"counts": counts, "tickets": tickets}


def get_plates_summary() -> dict:
    """Get success/failure counts from plates."""
    summary = {"success": 0, "failed": 0, "recent_success": [], "recent_failed": []}

    for outcome in ["success", "failed"]:
        dir_path = PLATES_DIR / outcome
        if dir_path.exists():
            files = sorted(dir_path.glob("*.json"), key=lambda f: f.stat().st_mtime, reverse=True)
            summary[outcome] = len(files)

            # Get 3 most recent
            for f in files[:3]:
                try:
                    data = json.loads(f.read_text())
                    summary[f"recent_{outcome}"].append(
                        {
                            "id": data.get("id", "?")[:8],
                            "desc": data.get("description", "?")[:30],
                            "time": data.get("completed_at", "?"),
                        }
                    )
                except:
                    pass

    return summary


def get_station_workloads() -> dict:
    """Get workload per station."""
    workloads = {}

    # Load station config
    stations_file = CONFIG_DIR / "stations.json"
    if stations_file.exists():
        config = json.loads(stations_file.read_text())
        for station in config.get("stations", {}).keys():
            workloads[station] = {"active": 0, "pending": 0, "blocked": 0}

    # Count tickets per station
    for status in ["pending", "active", "blocked"]:
        dir_path = TICKETS_DIR / status
        if dir_path.exists():
            for f in dir_path.glob("*.json"):
                try:
                    data = json.loads(f.read_text())
                    station = data.get("station")
                    if station:
                        if station not in workloads:
                            workloads[station] = {"active": 0, "pending": 0, "blocked": 0}
                        workloads[station][status] += 1
                except:
                    pass

    return workloads


def get_passes_queue() -> dict:
    """Get pending passes between stations."""
    passes = {"count": 0, "by_type": {}}

    if PASSES_DIR.exists():
        for f in PASSES_DIR.glob("**/*.md"):
            passes["count"] += 1
            # Extract pass type from parent dir
            pass_type = f.parent.name if f.parent != PASSES_DIR else "general"
            passes["by_type"][pass_type] = passes["by_type"].get(pass_type, 0) + 1

    return passes


def get_threshold_violations() -> list:
    """Check for tickets exceeding thresholds."""
    violations = []

    # Load thresholds
    thresholds_file = CONFIG_DIR / "thresholds.json"
    if thresholds_file.exists():
        config = json.loads(thresholds_file.read_text())
        time_max = config.get("time", {}).get("ticket_max_minutes", 10)
        cost_max = config.get("cost", {}).get("ticket_max_dollars", 0.50)
        turns_max = config.get("turns", {}).get("worker_max", 20)
    else:
        time_max, cost_max, turns_max = 10, 0.50, 20

    now = datetime.now()

    for status in ["active", "blocked"]:
        dir_path = TICKETS_DIR / status
        if dir_path.exists():
            for f in dir_path.glob("*.json"):
                try:
                    data = json.loads(f.read_text())
                    ticket_id = data.get("id", "?")[:8]

                    # Time check
                    if data.get("started_at"):
                        started = datetime.fromisoformat(data["started_at"])
                        elapsed_min = (now - started).total_seconds() / 60
                        if elapsed_min > time_max:
                            violations.append(f"⏰ {ticket_id}: {elapsed_min:.0f}m > {time_max}m")
                        elif elapsed_min > time_max * 0.8:
                            violations.append(
                                f"⚠️ {ticket_id}: {elapsed_min:.0f}m approaching limit"
                            )

                    # Cost check
                    cost = data.get("cost", 0)
                    if cost > cost_max:
                        violations.append(f"💰 {ticket_id}: ${cost:.2f} > ${cost_max:.2f}")

                    # Turns check
                    turns = data.get("turns", 0)
                    if turns > turns_max:
                        violations.append(f"🔄 {ticket_id}: {turns} turns > {turns_max}")

                except:
                    pass

    return violations


def get_worker_health() -> dict:
    """Check worker heartbeats."""
    health = {"total": 0, "healthy": 0, "stale": [], "last_update": None}

    if HEALTH_DIR.exists():
        now = datetime.now()
        cutoff_seconds = 120  # 2 min stale threshold

        for f in HEALTH_DIR.glob("*.json"):
            health["total"] += 1
            try:
                data = json.loads(f.read_text())
                last_beat = datetime.fromisoformat(data["last_beat"])
                health["last_update"] = last_beat.strftime("%H:%M:%S")

                if (now - last_beat).total_seconds() < cutoff_seconds:
                    health["healthy"] += 1
                else:
                    health["stale"].append(data.get("worker_id", f.stem)[:8])
            except:
                pass

    return health


def get_full_status() -> dict:
    """Get complete factory status."""
    return {
        "timestamp": datetime.now().isoformat(),
        "tickets": get_tickets_by_status(),
        "plates": get_plates_summary(),
        "stations": get_station_workloads(),
        "passes": get_passes_queue(),
        "violations": get_threshold_violations(),
        "workers": get_worker_health(),
    }


def format_bar(value: int, max_value: int, width: int = 20) -> str:
    """Format a progress bar."""
    if max_value == 0:
        pct = 0
    else:
        pct = min(value / max_value, 1.0)
    filled = int(pct * width)
    return "█" * filled + "░" * (width - filled)


def draw_dashboard(stdscr, status: dict):
    """Draw the dashboard using curses."""
    stdscr.clear()
    curses.start_color()
    curses.init_pair(1, curses.COLOR_GREEN, curses.COLOR_BLACK)
    curses.init_pair(2, curses.COLOR_YELLOW, curses.COLOR_BLACK)
    curses.init_pair(3, curses.COLOR_RED, curses.COLOR_BLACK)
    curses.init_pair(4, curses.COLOR_CYAN, curses.COLOR_BLACK)

    GREEN = curses.color_pair(1)
    YELLOW = curses.color_pair(2)
    RED = curses.color_pair(3)
    CYAN = curses.color_pair(4)

    row = 0
    max_y, max_x = stdscr.getmaxyx()

    # Header
    header = "═══════════════════════════════════════════════════════════"
    title = " 🍳 FACTORY STATUS DASHBOARD "
    stdscr.addstr(row, 0, header[: max_x - 1], CYAN)
    row += 1
    stdscr.addstr(row, 0, title[: max_x - 1], CYAN | curses.A_BOLD)
    stdscr.addstr(
        row, len(title), f" {datetime.now().strftime('%H:%M:%S')}"[: max_x - len(title) - 1]
    )
    row += 1
    stdscr.addstr(row, 0, header[: max_x - 1], CYAN)
    row += 2

    # Tickets Section
    tickets = status["tickets"]["counts"]
    stdscr.addstr(row, 0, "📋 TICKETS", curses.A_BOLD)
    row += 1
    total = sum(tickets.values())

    # Pending
    bar = format_bar(tickets["pending"], max(total, 1), 15)
    stdscr.addstr(row, 2, f"Pending:  {tickets['pending']:>3} ", YELLOW)
    stdscr.addstr(bar)
    row += 1

    # Active
    bar = format_bar(tickets["active"], max(total, 1), 15)
    stdscr.addstr(row, 2, f"Active:   {tickets['active']:>3} ", GREEN)
    stdscr.addstr(bar)
    row += 1

    # Blocked
    bar = format_bar(tickets["blocked"], max(total, 1), 15)
    color = RED if tickets["blocked"] > 0 else curses.A_NORMAL
    stdscr.addstr(row, 2, f"Blocked:  {tickets['blocked']:>3} ", color)
    stdscr.addstr(bar)
    row += 2

    # Station Workloads
    stations = status["stations"]
    if stations:
        stdscr.addstr(row, 0, "🏭 STATIONS", curses.A_BOLD)
        row += 1
        for station, loads in stations.items():
            total_load = loads["active"] + loads["pending"]
            indicator = "🟢" if loads["blocked"] == 0 else "🔴"
            line = f"  {indicator} {station[:12]:<12} A:{loads['active']} P:{loads['pending']} B:{loads['blocked']}"
            stdscr.addstr(row, 0, line[: max_x - 1])
            row += 1
        row += 1

    # Passes Queue
    passes = status["passes"]
    stdscr.addstr(row, 0, f"📤 PASSES: {passes['count']} pending", curses.A_BOLD)
    row += 1
    if passes["by_type"]:
        for ptype, count in list(passes["by_type"].items())[:3]:
            stdscr.addstr(row, 2, f"{ptype}: {count}")
            row += 1
    row += 1

    # Threshold Violations
    violations = status["violations"]
    color = RED if violations else GREEN
    stdscr.addstr(row, 0, f"⚡ THRESHOLDS: {len(violations)} violations", curses.A_BOLD | color)
    row += 1
    for v in violations[:5]:
        stdscr.addstr(row, 2, v[: max_x - 3], RED)
        row += 1
    if not violations:
        stdscr.addstr(row, 2, "All clear ✓", GREEN)
        row += 1
    row += 1

    # Plates Summary
    plates = status["plates"]
    stdscr.addstr(row, 0, "🍽️  PLATES", curses.A_BOLD)
    row += 1
    stdscr.addstr(row, 2, f"✅ Success: {plates['success']}", GREEN)
    stdscr.addstr(
        row, 20, f"❌ Failed: {plates['failed']}", RED if plates["failed"] > 0 else curses.A_NORMAL
    )
    row += 2

    # Recent completions
    if plates["recent_success"]:
        stdscr.addstr(row, 2, "Recent success:", curses.A_DIM)
        row += 1
        for p in plates["recent_success"][:2]:
            stdscr.addstr(row, 4, f"{p['id']}: {p['desc']}"[: max_x - 5], GREEN)
            row += 1

    row += 1

    # Worker Health
    workers = status["workers"]
    color = GREEN if not workers["stale"] else YELLOW
    stdscr.addstr(
        row,
        0,
        f"💓 WORKERS: {workers['healthy']}/{workers['total']} healthy",
        curses.A_BOLD | color,
    )
    row += 1
    if workers["stale"]:
        stdscr.addstr(row, 2, f"Stale: {', '.join(workers['stale'][:3])}", YELLOW)
        row += 1

    # Footer
    row = max_y - 2
    stdscr.addstr(row, 0, "─" * min(60, max_x - 1), CYAN)
    row += 1
    stdscr.addstr(row, 0, "Press 'q' to quit, 'r' to refresh", curses.A_DIM)

    stdscr.refresh()


def run_interactive():
    """Run the interactive dashboard."""

    def main(stdscr):
        stdscr.nodelay(True)
        curses.curs_set(0)

        while True:
            status = get_full_status()
            draw_dashboard(stdscr, status)

            # Check for input
            try:
                key = stdscr.getch()
                if key == ord("q"):
                    break
                elif key == ord("r"):
                    continue  # Immediate refresh
            except:
                pass

            time.sleep(2)  # Refresh every 2 seconds

    curses.wrapper(main)


def print_snapshot():
    """Print a single status snapshot to terminal."""
    status = get_full_status()
    tickets = status["tickets"]["counts"]
    plates = status["plates"]
    violations = status["violations"]
    stations = status["stations"]

    print("\n🍳 FACTORY STATUS")
    print("=" * 50)
    print(
        f"📋 Tickets: {tickets['pending']} pending | {tickets['active']} active | {tickets['blocked']} blocked"
    )
    print(f"🍽️  Plates: {plates['success']} success | {plates['failed']} failed")
    print(f"📤 Passes: {status['passes']['count']} pending")
    print(f"💓 Workers: {status['workers']['healthy']}/{status['workers']['total']} healthy")

    if stations:
        print("\n🏭 Station Workloads:")
        for station, loads in stations.items():
            print(f"   {station}: A:{loads['active']} P:{loads['pending']} B:{loads['blocked']}")

    if violations:
        print(f"\n⚡ Violations ({len(violations)}):")
        for v in violations[:5]:
            print(f"   {v}")
    else:
        print("\n⚡ No threshold violations ✓")

    print("=" * 50)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Factory Status Dashboard")
    parser.add_argument("--once", action="store_true", help="Print single snapshot")
    parser.add_argument("--json", action="store_true", help="Output as JSON")
    args = parser.parse_args()

    if args.json:
        print(json.dumps(get_full_status(), indent=2, default=str))
    elif args.once:
        print_snapshot()
    else:
        run_interactive()
