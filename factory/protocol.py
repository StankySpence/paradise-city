"""
Factory Protocol - Monitoring & Tracking

Factory terminology for Claude orchestration:
- services (formerly sessions) - each "shift" or ticket set
- cooks (formerly agents) - workers at stations
- equipment_usage (formerly mcp_usage) - tool usage
- tickets (formerly events) - orders and callbacks
- recipes (formerly learnings) - what we've learned
- specials (formerly reflections) - synthesized insights

Backward-compatible views exist for old code.
"""

import json
import sqlite3
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

# Database paths
DB_DIR = Path.home() / ".autonomous" / "db"
DB_PATH = DB_DIR / "orchestrator.db"

# Factory station mapping
STATION_MAP = {
    # Agent type → Station name
    "research": "researcher",       # Research, analysis
    "plan": "coordinator",          # Planning, coordination
    "implement": "builder",         # Implementation, construction
    "debug": "verifier",            # Testing, verification
    "review": "dispatcher",         # QA, dispatch
    "explore": "prep_worker",       # Setup, preparation
    "general-purpose": "worker",    # General work
}

# Heat levels (model intensity)
HEAT_LEVEL_MAP = {
    "haiku": "low",
    "sonnet": "medium",
    "opus": "high",
}

# Cuisine mapping (tech stack → cuisine)
CUISINE_MAP = {
    "nextjs": "Asian Fusion",
    "python": "Italian",
    "rust": "French",
    "react": "Mexican",
    "node": "American",
    "monorepo": "Fusion",
}


def get_connection() -> sqlite3.Connection:
    """Get database connection with row factory."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


# ============================================================================
# SERVICE MANAGEMENT (formerly sessions)
# ============================================================================

def start_service(restaurant_path: str | None = None, cuisine: str | None = None) -> str:
    """
    Start a new service (shift).

    Args:
        restaurant_path: Path to the project (restaurant)
        cuisine: Tech stack type (auto-detected if not provided)

    Returns:
        Service ID (UUID)
    """
    service_id = str(uuid.uuid4())
    conn = get_connection()
    conn.execute(
        "INSERT INTO services (id, restaurant_path, cuisine) VALUES (?, ?, ?)",
        (service_id, restaurant_path, cuisine),
    )
    conn.commit()
    conn.close()
    return service_id


def end_service(service_id: str, status: str = "completed") -> None:
    """
    Close service with final status.

    Args:
        service_id: Service to close
        status: Final status (completed, failed)
    """
    conn = get_connection()

    # Calculate total tokens from cooks
    row = conn.execute(
        "SELECT COALESCE(SUM(tokens_used), 0) as total FROM cooks WHERE service_id = ?",
        (service_id,),
    ).fetchone()
    total_tokens = row["total"] if row else 0

    conn.execute(
        """UPDATE services
           SET ended_at = CURRENT_TIMESTAMP, status = ?, total_tokens = ?
           WHERE id = ?""",
        (status, total_tokens, service_id),
    )
    conn.commit()
    conn.close()


def get_active_services() -> list[dict]:
    """
    List all active services (shifts in progress).

    Returns:
        List of active service dicts
    """
    conn = get_connection()
    rows = conn.execute(
        """SELECT s.*,
                  (SELECT COUNT(*) FROM cooks WHERE service_id = s.id AND status = 'working') as active_cooks,
                  (SELECT COUNT(*) FROM cooks WHERE service_id = s.id) as total_cooks
           FROM services s
           WHERE s.status = 'active'
           ORDER BY s.started_at DESC"""
    ).fetchall()
    conn.close()
    return [dict(row) for row in rows]


# ============================================================================
# COOK MANAGEMENT (formerly agents)
# ============================================================================

def hire_cook(
    service_id: str,
    station: str,
    role: str = "worker",
    parent_cook_id: str | None = None,
    heat_level: str = "medium",
) -> str:
    """
    Bring a cook onto the line.

    Args:
        service_id: Parent service ID
        station: Station assignment (builder, coordinator, prep_worker, researcher, verifier)
        role: Worker's role (supervisor, coordinator, worker)
        parent_cook_id: Parent cook if spawned by another
        heat_level: Model intensity (low=haiku, medium=sonnet, high=opus)

    Returns:
        Cook ID (UUID)
    """
    cook_id = str(uuid.uuid4())
    conn = get_connection()
    conn.execute(
        """INSERT INTO cooks (id, service_id, station, role, parent_cook_id, heat_level)
           VALUES (?, ?, ?, ?, ?, ?)""",
        (cook_id, service_id, station, role, parent_cook_id, heat_level),
    )
    conn.commit()
    conn.close()

    # Log to ticket system
    write_ticket(service_id, cook_id, "fire", {"station": station, "role": role, "heat": heat_level})

    return cook_id


def cook_done(cook_id: str, status: str = "done", tokens_used: int = 0) -> None:
    """
    Cook finishes their work.

    Args:
        cook_id: Cook ID
        status: Final status (done, fired=error)
        tokens_used: Total tokens consumed
    """
    conn = get_connection()
    conn.execute(
        """UPDATE cooks
           SET completed_at = CURRENT_TIMESTAMP, status = ?, tokens_used = ?
           WHERE id = ?""",
        (status, tokens_used, cook_id),
    )
    conn.commit()

    # Get service_id for ticket
    row = conn.execute("SELECT service_id FROM cooks WHERE id = ?", (cook_id,)).fetchone()
    conn.close()

    if row:
        write_ticket(row["service_id"], cook_id, "pickup", {"status": status, "tokens": tokens_used})


# ============================================================================
# TICKET SYSTEM (formerly events)
# ============================================================================

def write_ticket(
    service_id: str,
    cook_id: str | None,
    ticket_type: str,
    data: dict[str, Any] | None = None,
) -> int:
    """
    Write a ticket (order, callback, etc).

    Ticket types:
    - order: New work request
    - fire: Cook starts working
    - pickup: Dish ready for pass
    - refire: Needs to be redone
    - error: Something went wrong

    Args:
        service_id: Service this ticket belongs to
        cook_id: Cook handling the ticket
        ticket_type: Type of ticket
        data: Ticket-specific data

    Returns:
        Ticket ID
    """
    conn = get_connection()
    cursor = conn.execute(
        """INSERT INTO tickets (service_id, cook_id, ticket_type, data)
           VALUES (?, ?, ?, ?)""",
        (service_id, cook_id, ticket_type, json.dumps(data) if data else None),
    )
    ticket_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return ticket_id


# ============================================================================
# EQUIPMENT TRACKING (formerly mcp_usage)
# ============================================================================

def use_equipment(
    cook_id: str,
    equipment: str,
    tool_name: str,
    duration_ms: int,
    success: bool,
) -> int:
    """
    Track equipment (MCP tool) usage.

    Args:
        cook_id: Cook using the equipment
        equipment: MCP server name
        tool_name: Tool being used
        duration_ms: Usage duration
        success: Whether it worked

    Returns:
        Usage record ID
    """
    conn = get_connection()
    cursor = conn.execute(
        """INSERT INTO equipment_usage (cook_id, equipment, tool_name, duration_ms, success)
           VALUES (?, ?, ?, ?, ?)""",
        (cook_id, equipment, tool_name, duration_ms, success),
    )
    usage_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return usage_id


# ============================================================================
# RECIPE BOOK (formerly learnings)
# ============================================================================

def add_recipe(
    content: str,
    importance: int = 5,
    cuisine: str | None = None,
    restaurant: str | None = None,
    service_id: str | None = None,
    embedding: bytes | None = None,
) -> str:
    """
    Add a recipe (learning) to the book.

    Args:
        content: The recipe/learning content
        importance: 1-10 scale
        cuisine: Domain (dev, business, personal)
        restaurant: Project name
        service_id: Service where learned
        embedding: Vector for semantic search

    Returns:
        Recipe ID
    """
    recipe_id = str(uuid.uuid4())
    conn = get_connection()
    conn.execute(
        """INSERT INTO recipes (id, service_id, content, importance, cuisine, restaurant, embedding)
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        (recipe_id, service_id, content, importance, cuisine, restaurant, embedding),
    )
    conn.commit()
    conn.close()
    return recipe_id


def create_special(
    synthesis: str,
    recipe_ids: list[str],
    trigger: str = "importance_threshold",
) -> str:
    """
    Create a special (reflection) from multiple recipes.

    Args:
        synthesis: The synthesized insight
        recipe_ids: IDs of contributing recipes
        trigger: What triggered this (importance_threshold, shift_end, supervisor_review)

    Returns:
        Special ID
    """
    special_id = str(uuid.uuid4())
    conn = get_connection()
    conn.execute(
        """INSERT INTO specials (id, trigger, synthesis, recipe_ids)
           VALUES (?, ?, ?, ?)""",
        (special_id, trigger, synthesis, json.dumps(recipe_ids)),
    )
    conn.commit()
    conn.close()
    return special_id


def get_top_recipes(min_importance: int = 7, limit: int = 50) -> list[dict]:
    """
    Get high-importance recipes for creating specials.

    Args:
        min_importance: Minimum importance threshold
        limit: Max recipes to return

    Returns:
        List of recipe dicts
    """
    conn = get_connection()
    rows = conn.execute(
        """SELECT * FROM recipes
           WHERE importance >= ?
           ORDER BY importance DESC, created_at DESC
           LIMIT ?""",
        (min_importance, limit),
    ).fetchall()
    conn.close()
    return [dict(row) for row in rows]


# ============================================================================
# STATISTICS & REPORTING
# ============================================================================

def get_service_stats(service_id: str) -> dict:
    """
    Get comprehensive service statistics.

    Args:
        service_id: Service to get stats for

    Returns:
        Dict with service stats
    """
    conn = get_connection()

    service = conn.execute(
        "SELECT * FROM services WHERE id = ?", (service_id,)
    ).fetchone()

    if not service:
        conn.close()
        return {}

    # Cook stats
    cooks = conn.execute(
        """SELECT station, role, status, heat_level, tokens_used,
                  strftime('%s', completed_at) - strftime('%s', spawned_at) as duration_sec
           FROM cooks WHERE service_id = ?""",
        (service_id,),
    ).fetchall()

    # Equipment stats
    equipment_stats = conn.execute(
        """SELECT equipment, tool_name, COUNT(*) as uses,
                  AVG(duration_ms) as avg_duration, SUM(success) as successes
           FROM equipment_usage e
           JOIN cooks c ON e.cook_id = c.id
           WHERE c.service_id = ?
           GROUP BY equipment, tool_name
           ORDER BY uses DESC""",
        (service_id,),
    ).fetchall()

    # Ticket counts
    ticket_counts = conn.execute(
        """SELECT ticket_type, COUNT(*) as count
           FROM tickets WHERE service_id = ?
           GROUP BY ticket_type""",
        (service_id,),
    ).fetchall()

    # Recent tickets
    recent_tickets = conn.execute(
        """SELECT * FROM tickets
           WHERE service_id = ?
           ORDER BY timestamp DESC LIMIT 20""",
        (service_id,),
    ).fetchall()

    conn.close()

    return {
        "service": dict(service),
        "cooks": {
            "total": len(cooks),
            "by_station": {},
            "by_status": {},
            "by_heat": {},
            "total_tokens": sum(c["tokens_used"] or 0 for c in cooks),
        },
        "equipment_usage": [dict(e) for e in equipment_stats],
        "ticket_counts": {t["ticket_type"]: t["count"] for t in ticket_counts},
        "recent_tickets": [dict(t) for t in recent_tickets],
    }


# ============================================================================
# BACKWARD COMPATIBILITY ALIASES
# ============================================================================

# These use the views for backward compatibility
create_session = start_service
end_session = end_service
get_active_sessions = get_active_services

def create_agent(session_id: str, agent_type: str, parent_id: str | None = None, model: str = "sonnet") -> str:
    """Backward compatible - maps agent type to station."""
    station = STATION_MAP.get(agent_type, "worker")
    heat = HEAT_LEVEL_MAP.get(model, "medium")
    return hire_cook(session_id, station, "worker", parent_id, heat)

def complete_agent(agent_id: str, status: str = "completed", tokens_used: int = 0) -> None:
    """Backward compatible."""
    cook_status = "done" if status == "completed" else "fired"
    cook_done(agent_id, cook_status, tokens_used)

log_event = write_ticket
log_mcp_call = lambda agent_id, server, tool, dur, success: use_equipment(agent_id, server, tool, dur, success)
add_learning = add_recipe
create_reflection = create_special
get_learnings_by_importance = get_top_recipes
get_session_stats = get_service_stats


if __name__ == "__main__":
    print("Factory Protocol ready")
    print(f"Database: {DB_PATH}")
    services = get_active_services()
    print(f"Active services: {len(services)}")
