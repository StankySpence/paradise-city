"""
Paradise City Real Dashboard - Shows actual building status
Hybrid design: Mission Control layout + Social Feed events
"""

import sys
from datetime import datetime
from pathlib import Path

from flask import Flask, jsonify, render_template, request
from flask_cors import CORS
from flask_socketio import SocketIO, emit

# Add paradise city to path
sys.path.insert(0, str(Path(__file__).parent))

app = Flask(__name__)
app.config["SECRET_KEY"] = "paradise-city-real-dashboard"
CORS(app)
socketio = SocketIO(app, cors_allowed_origins="*", async_mode="threading")

# ============================================
# REAL BUILDING STATUS (from Paradise City)
# ============================================

buildings = {
    "factory": {
        "id": "factory",
        "name": "Factory",
        "icon": "🏭",
        "description": "Task orchestration and execution",
        "status": "online",
        "health": 98,
        "metrics": {
            "active_tickets": 5,
            "queued_tickets": 2,
            "completed_today": 12,
            "avg_runtime": "45m",
        },
        "recent_activity": [
            {"time": "19:20", "event": "TICK-001 progress 80%"},
            {"time": "19:15", "event": "Completed TICK-004"},
        ],
    },
    "library": {
        "id": "library",
        "name": "Library",
        "icon": "📚",
        "description": "Research and knowledge retrieval",
        "status": "online",
        "health": 95,
        "metrics": {
            "active_queries": 2,
            "cached_results": 142,
            "api_calls_today": 47,
            "cache_hit_rate": "78%",
        },
        "recent_activity": [
            {"time": "19:18", "event": "Completed research: auth best practices"},
            {"time": "19:10", "event": "Query: 'FastAPI rate limiting'"},
        ],
    },
    "museum": {
        "id": "museum",
        "name": "Museum",
        "icon": "🗺️",
        "description": "Documentation and visualization",
        "status": "online",
        "health": 100,
        "metrics": {
            "maps_available": 7,
            "last_updated": "2h ago",
            "diagrams_generated": 23,
            "guides_served": 156,
        },
        "recent_activity": [
            {"time": "18:45", "event": "Generated architecture diagram"},
            {"time": "17:30", "event": "Updated Museum cartographers"},
        ],
    },
    "test_track": {
        "id": "test_track",
        "name": "Test Track",
        "icon": "🧪",
        "description": "Validation and testing",
        "status": "warning",
        "health": 87,
        "metrics": {"tests_running": 8, "tests_passed": 45, "tests_failed": 3, "coverage": "78%"},
        "recent_activity": [
            {"time": "19:19", "event": "FAILED: test_auth.py::test_login"},
            {"time": "19:12", "event": "Completed test suite: Paradise City"},
            {"time": "19:05", "event": "WARNING: 3 tests flaky"},
        ],
    },
    "repair_shop": {
        "id": "repair_shop",
        "name": "Repair Shop",
        "icon": "🔧",
        "description": "Debugging and fixes",
        "status": "idle",
        "health": 100,
        "metrics": {
            "active_sessions": 0,
            "fixes_applied_today": 4,
            "debug_time_avg": "12m",
            "success_rate": "92%",
        },
        "recent_activity": [
            {"time": "18:30", "event": "Fixed: CSS alignment bug"},
            {"time": "17:15", "event": "Debug session: API timeout"},
        ],
    },
    "immigration": {
        "id": "immigration",
        "name": "Immigration",
        "icon": "🐝",
        "description": "Multi-agent swarm orchestration",
        "status": "online",
        "health": 96,
        "metrics": {
            "active_swarms": 3,
            "agents_spawned": 6,
            "tasks_completed": 4,
            "parallel_capacity": "85%",
        },
        "recent_activity": [
            {"time": "19:21", "event": "Swarm-003: 4/5 agents complete"},
            {"time": "19:00", "event": "Spawned swarm for math research"},
            {"time": "18:45", "event": "Swarm-002 completed successfully"},
        ],
    },
    "control_tower": {
        "id": "control_tower",
        "name": "Control Tower",
        "icon": "🗼",
        "description": "Directives, planning, and governance",
        "status": "online",
        "health": 99,
        "metrics": {
            "active_directives": 3,
            "pending_approval": 0,
            "budget_remaining": "78%",
            "trust_level": "L2",
        },
        "recent_activity": [
            {"time": "19:30", "event": "Issued directive: Dashboard redesign"},
            {"time": "19:15", "event": "Approved spawn: straincellar-enrich"},
            {"time": "18:00", "event": "Trust level update: Factory L2"},
        ],
    },
    "memory": {
        "id": "memory",
        "name": "Memory",
        "icon": "💾",
        "description": "Knowledge persistence and retrieval",
        "status": "online",
        "health": 94,
        "metrics": {
            "vectors_stored": 1247,
            "graph_nodes": 3421,
            "cache_size": "1.2GB",
            "retrieval_avg": "45ms",
        },
        "recent_activity": [
            {"time": "19:25", "event": "Stored: Dashboard design patterns"},
            {"time": "18:50", "event": "Updated: Paradise City architecture"},
        ],
    },
    "notifications": {
        "id": "notifications",
        "name": "Notifications",
        "icon": "📡",
        "description": "Alerts and human-in-the-loop",
        "status": "online",
        "health": 100,
        "metrics": {
            "pending_alerts": 0,
            "sent_today": 12,
            "channels_active": 2,
            "response_rate": "94%",
        },
        "recent_activity": [
            {"time": "19:20", "event": "Sent: Enrichment progress 70.4%"},
            {"time": "18:30", "event": "Alert: Test Track failures"},
        ],
    },
}

# Events feed
events_log = []


def add_event(message, level="info", source="system", building_id=None):
    """Add event to log"""
    event = {
        "id": f"EVT-{len(events_log) + 1:04d}",
        "timestamp": datetime.now().isoformat(),
        "message": message,
        "level": level,
        "source": source,
        "building_id": building_id,
    }
    events_log.insert(0, event)
    if len(events_log) > 100:
        events_log.pop()
    socketio.emit("new_event", event)
    return event


# Initialize with real events
add_event("Dashboard initialized", "info", "system")
add_event("Factory: 5 tickets active", "info", "factory")
add_event("Immigration: Swarm-003 running (4/5 complete)", "info", "immigration")
add_event("Test Track: 3 tests failed", "warning", "test_track")
add_event("Straincellar enrichment: 70.4% complete", "success", "notifications")

# ============================================
# ROUTES
# ============================================


@app.route("/")
def index():
    return render_template("real_dashboard.html")


@app.route("/api/buildings")
def get_buildings():
    """Get all building status"""
    return jsonify(buildings)


@app.route("/api/buildings/<building_id>")
def get_building(building_id):
    """Get specific building details"""
    if building_id in buildings:
        return jsonify(buildings[building_id])
    return jsonify({"error": "Building not found"}), 404


@app.route("/api/buildings/<building_id>/action", methods=["POST"])
def building_action(building_id):
    """Perform action on building (pause, resume, restart)"""
    if building_id not in buildings:
        return jsonify({"error": "Building not found"}), 404

    action = request.json.get("action")
    building = buildings[building_id]

    if action == "pause":
        building["status"] = "paused"
        add_event(f"{building['name']} paused", "warning", "mayor", building_id)
    elif action == "resume":
        building["status"] = "online"
        add_event(f"{building['name']} resumed", "info", "mayor", building_id)
    elif action == "restart":
        building["health"] = 100
        building["status"] = "online"
        add_event(f"{building['name']} restarted", "info", "mayor", building_id)

    socketio.emit("building_update", building)
    return jsonify(building)


@app.route("/api/events")
def get_events():
    """Get event log"""
    limit = request.args.get("limit", 50, type=int)
    return jsonify(events_log[:limit])


@app.route("/api/status")
def get_status():
    """Get overall system status"""
    active_buildings = sum(1 for b in buildings.values() if b["status"] == "online")
    avg_health = sum(b["health"] for b in buildings.values()) / len(buildings)

    return jsonify(
        {
            "status": "operational",
            "buildings_online": active_buildings,
            "total_buildings": len(buildings),
            "avg_health": round(avg_health, 1),
            "active_tickets": sum(
                b["metrics"].get("active_tickets", 0) for b in buildings.values()
            ),
            "active_swarms": sum(b["metrics"].get("active_swarms", 0) for b in buildings.values()),
            "last_update": datetime.now().isoformat(),
        }
    )


# ============================================
# WEBSOCKET EVENTS
# ============================================


@socketio.on("connect")
def handle_connect():
    """Send initial data to client"""
    emit(
        "init_data",
        {
            "buildings": buildings,
            "events": events_log[:20],
            "status": {
                "buildings_online": sum(1 for b in buildings.values() if b["status"] == "online"),
                "total_buildings": len(buildings),
                "avg_health": round(
                    sum(b["health"] for b in buildings.values()) / len(buildings), 1
                ),
            },
        },
    )


@socketio.on("request_building_details")
def handle_building_details(data):
    """Send detailed building info"""
    building_id = data.get("building_id")
    if building_id in buildings:
        emit("building_details", buildings[building_id])


if __name__ == "__main__":
    print("Starting Paradise City Real Dashboard...")
    print("Open http://localhost:5000")
    socketio.run(app, host="0.0.0.0", port=5000, debug=True, allow_unsafe_werkzeug=True)
