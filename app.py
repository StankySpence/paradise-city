"""
Paradise City Mayor Dashboard - Backend
Real-time city management dashboard with Flask + SocketIO
"""

import os
import random
import time
from datetime import datetime
from threading import Thread

from flask import Flask, jsonify, render_template, request
from flask_cors import CORS
from flask_socketio import SocketIO, emit

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("PARADISE_SECRET_KEY", "change-me-in-production")
CORS(app)
socketio = SocketIO(app, cors_allowed_origins="*", async_mode="threading")

# ============================================
# CITY STATE DATA
# ============================================

city_state = {
    "city_name": "Paradise City",
    "mayor": "Mayor",
    "status": "operational",
    "population": 2847500,
    "budget": 450000000,
    "happiness": 78,
    "last_updated": datetime.now().isoformat(),
}

# Buildings data with health, status, and metrics
buildings = {
    "city_hall": {
        "id": "city_hall",
        "name": "City Hall",
        "type": "government",
        "status": "online",
        "health": 98,
        "max_health": 100,
        "occupancy": 85,
        "power_usage": 450,
        "water_usage": 200,
        "alerts": [],
        "coordinates": {"x": 50, "y": 50},
    },
    "power_plant_alpha": {
        "id": "power_plant_alpha",
        "name": "Power Plant Alpha",
        "type": "power",
        "status": "online",
        "health": 87,
        "max_health": 100,
        "output": 850,
        "capacity": 1000,
        "power_usage": 0,
        "water_usage": 500,
        "alerts": ["maintenance_due"],
        "coordinates": {"x": 20, "y": 30},
    },
    "power_plant_beta": {
        "id": "power_plant_beta",
        "name": "Power Plant Beta",
        "type": "power",
        "status": "online",
        "health": 92,
        "max_health": 100,
        "output": 720,
        "capacity": 800,
        "power_usage": 0,
        "water_usage": 400,
        "alerts": [],
        "coordinates": {"x": 80, "y": 70},
    },
    "water_treatment": {
        "id": "water_treatment",
        "name": "Water Treatment Facility",
        "type": "water",
        "status": "online",
        "health": 94,
        "max_health": 100,
        "output": 12000,
        "capacity": 15000,
        "power_usage": 800,
        "water_usage": 0,
        "alerts": [],
        "coordinates": {"x": 30, "y": 60},
    },
    "hospital_central": {
        "id": "hospital_central",
        "name": "Central Hospital",
        "type": "healthcare",
        "status": "online",
        "health": 96,
        "max_health": 100,
        "occupancy": 72,
        "power_usage": 1200,
        "water_usage": 800,
        "alerts": [],
        "coordinates": {"x": 45, "y": 45},
    },
    "police_hq": {
        "id": "police_hq",
        "name": "Police Headquarters",
        "type": "security",
        "status": "online",
        "health": 91,
        "max_health": 100,
        "occupancy": 65,
        "power_usage": 600,
        "water_usage": 200,
        "alerts": [],
        "coordinates": {"x": 55, "y": 40},
    },
    "fire_station_1": {
        "id": "fire_station_1",
        "name": "Fire Station #1",
        "type": "emergency",
        "status": "online",
        "health": 88,
        "max_health": 100,
        "occupancy": 45,
        "power_usage": 300,
        "water_usage": 400,
        "alerts": [],
        "coordinates": {"x": 25, "y": 45},
    },
    "residential_district_north": {
        "id": "residential_district_north",
        "name": "North Residential",
        "type": "residential",
        "status": "online",
        "health": 85,
        "max_health": 100,
        "occupancy": 92,
        "power_usage": 2500,
        "water_usage": 1800,
        "alerts": ["power_fluctuation"],
        "coordinates": {"x": 40, "y": 20},
    },
    "residential_district_south": {
        "id": "residential_district_south",
        "name": "South Residential",
        "type": "residential",
        "status": "online",
        "health": 89,
        "max_health": 100,
        "occupancy": 78,
        "power_usage": 2100,
        "water_usage": 1500,
        "alerts": [],
        "coordinates": {"x": 60, "y": 80},
    },
    "industrial_zone": {
        "id": "industrial_zone",
        "name": "Industrial Zone",
        "type": "industrial",
        "status": "warning",
        "health": 72,
        "max_health": 100,
        "occupancy": 68,
        "power_usage": 3500,
        "water_usage": 2200,
        "alerts": ["pollution_high", "structural_stress"],
        "coordinates": {"x": 75, "y": 25},
    },
    "tech_hub": {
        "id": "tech_hub",
        "name": "Paradise Tech Hub",
        "type": "commercial",
        "status": "online",
        "health": 97,
        "max_health": 100,
        "occupancy": 88,
        "power_usage": 1800,
        "water_usage": 600,
        "alerts": [],
        "coordinates": {"x": 35, "y": 35},
    },
    "central_mall": {
        "id": "central_mall",
        "name": "Paradise Mall",
        "type": "commercial",
        "status": "online",
        "health": 93,
        "max_health": 100,
        "occupancy": 76,
        "power_usage": 2200,
        "water_usage": 700,
        "alerts": [],
        "coordinates": {"x": 50, "y": 55},
    },
    "stadium": {
        "id": "stadium",
        "name": "Paradise Stadium",
        "type": "entertainment",
        "status": "offline",
        "health": 45,
        "max_health": 100,
        "occupancy": 0,
        "power_usage": 0,
        "water_usage": 50,
        "alerts": ["system_failure", "maintenance_critical"],
        "coordinates": {"x": 65, "y": 60},
    },
}

# Active directives
directives = [
    {
        "id": "DIR-001",
        "title": "Reduce Industrial Emissions",
        "type": "environmental",
        "priority": "high",
        "status": "active",
        "target": "industrial_zone",
        "issued_at": datetime.now().isoformat(),
        "description": "Reduce pollution output by 25% within 48 hours",
    },
    {
        "id": "DIR-002",
        "title": "Emergency Power Maintenance",
        "type": "maintenance",
        "priority": "critical",
        "status": "active",
        "target": "power_plant_alpha",
        "issued_at": datetime.now().isoformat(),
        "description": "Schedule immediate maintenance window for transformer replacement",
    },
    {
        "id": "DIR-003",
        "title": "Stadium Renovation",
        "type": "infrastructure",
        "priority": "medium",
        "status": "pending",
        "target": "stadium",
        "issued_at": datetime.now().isoformat(),
        "description": "Complete renovation of stadium electrical systems",
    },
]

# Event log
events_log = []

# Swarm/Spawn control
swarm_control = {
    "drones_active": 24,
    "drones_total": 30,
    "bots_active": 156,
    "bots_total": 200,
    "maintenance_mode": False,
    "auto_spawn": True,
    "patrol_intensity": "normal",
}

# Manual overrides
overrides = {
    "emergency_lockdown": False,
    "power_rationing": False,
    "water_rationing": False,
    "traffic_manual": False,
    "building_lockdowns": [],
}


def add_event(message, level="info", source="system", building_id=None):
    """Add an event to the log"""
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

    # Emit to all connected clients
    socketio.emit("new_event", event)
    return event


# Initialize with some events
add_event("Mayor Dashboard initialized", "info", "system")
add_event("Power Plant Alpha maintenance scheduled", "warning", "scheduler", "power_plant_alpha")
add_event("Stadium electrical system failure detected", "critical", "monitoring", "stadium")

# ============================================
# SIMULATION THREAD
# ============================================


def simulation_loop():
    """Background thread for simulating city changes"""
    while True:
        time.sleep(5)

        # Randomly fluctuate building health
        for building_id, building in buildings.items():
            if building["status"] != "offline":
                change = random.uniform(-2, 2)
                building["health"] = max(0, min(100, building["health"] + change))

                # Update status based on health
                if building["health"] < 30:
                    building["status"] = "critical"
                    if random.random() < 0.1:
                        add_event(
                            f"{building['name']} health critical!",
                            "critical",
                            "monitoring",
                            building_id,
                        )
                elif building["health"] < 60:
                    building["status"] = "warning"
                else:
                    building["status"] = "online"

                # Fluctuate occupancy (if applicable)
                if "occupancy" in building:
                    building["occupancy"] = max(
                        0, min(100, building["occupancy"] + random.randint(-5, 5))
                    )

        # Random events
        if random.random() < 0.05:
            event_types = [
                ("Power fluctuation detected in grid sector 7", "warning", "power_grid"),
                ("Traffic congestion in downtown area", "info", "traffic_control"),
                ("Unauthorized drone detected in restricted airspace", "warning", "security"),
                ("Water pressure normal across all districts", "info", "water_system"),
                ("Air quality index improving", "success", "environmental"),
            ]
            msg, level, source = random.choice(event_types)
            add_event(msg, level, source)

        # Update city stats
        city_state["happiness"] = max(0, min(100, city_state["happiness"] + random.randint(-2, 2)))
        city_state["last_updated"] = datetime.now().isoformat()

        # Emit updates
        socketio.emit("buildings_update", buildings)
        socketio.emit("city_state_update", city_state)


# Start simulation thread
sim_thread = Thread(target=simulation_loop, daemon=True)
sim_thread.start()

# ============================================
# ROUTES
# ============================================


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/city/state")
def get_city_state():
    return jsonify(city_state)


@app.route("/api/buildings")
def get_buildings():
    return jsonify(buildings)


@app.route("/api/buildings/<building_id>")
def get_building(building_id):
    if building_id in buildings:
        return jsonify(buildings[building_id])
    return jsonify({"error": "Building not found"}), 404


@app.route("/api/directives")
def get_directives():
    return jsonify(directives)


@app.route("/api/directives", methods=["POST"])
def create_directive():
    data = request.json
    new_directive = {
        "id": f"DIR-{len(directives) + 1:03d}",
        "title": data.get("title", "New Directive"),
        "type": data.get("type", "general"),
        "priority": data.get("priority", "medium"),
        "status": "active",
        "target": data.get("target"),
        "issued_at": datetime.now().isoformat(),
        "description": data.get("description", ""),
    }
    directives.insert(0, new_directive)
    add_event(f"New directive issued: {new_directive['title']}", "info", "mayor_office")
    socketio.emit("directives_update", directives)
    return jsonify(new_directive), 201


@app.route("/api/directives/<directive_id>/cancel", methods=["POST"])
def cancel_directive(directive_id):
    for directive in directives:
        if directive["id"] == directive_id:
            directive["status"] = "cancelled"
            add_event(f"Directive cancelled: {directive['title']}", "warning", "mayor_office")
            socketio.emit("directives_update", directives)
            return jsonify(directive)
    return jsonify({"error": "Directive not found"}), 404


@app.route("/api/events")
def get_events():
    limit = request.args.get("limit", 50, type=int)
    return jsonify(events_log[:limit])


@app.route("/api/swarm/status")
def get_swarm_status():
    return jsonify(swarm_control)


@app.route("/api/swarm/control", methods=["POST"])
def update_swarm_control():
    data = request.json
    for key, value in data.items():
        if key in swarm_control:
            swarm_control[key] = value
    add_event("Swarm control parameters updated", "info", "mayor_office")
    socketio.emit("swarm_update", swarm_control)
    return jsonify(swarm_control)


@app.route("/api/overrides")
def get_overrides():
    return jsonify(overrides)


@app.route("/api/overrides", methods=["POST"])
def update_overrides():
    data = request.json
    for key, value in data.items():
        if key in overrides:
            overrides[key] = value
            if isinstance(value, bool) and value:
                add_event(f"Manual override activated: {key}", "warning", "mayor_office")
    socketio.emit("overrides_update", overrides)
    return jsonify(overrides)


@app.route("/api/buildings/<building_id>/toggle", methods=["POST"])
def toggle_building(building_id):
    if building_id in buildings:
        building = buildings[building_id]
        if building["status"] == "offline":
            building["status"] = "online"
            building["health"] = max(50, building["health"])
            add_event(f"{building['name']} brought online", "success", "mayor_office", building_id)
        else:
            building["status"] = "offline"
            add_event(f"{building['name']} shut down", "warning", "mayor_office", building_id)
        socketio.emit("buildings_update", buildings)
        return jsonify(building)
    return jsonify({"error": "Building not found"}), 404


@app.route("/api/buildings/<building_id>/repair", methods=["POST"])
def repair_building(building_id):
    if building_id in buildings:
        building = buildings[building_id]
        old_health = building["health"]
        building["health"] = min(100, building["health"] + 20)
        if building["health"] > 60:
            building["status"] = "online"
        add_event(
            f"{building['name']} repaired: {old_health:.1f}% → {building['health']:.1f}%",
            "success",
            "maintenance",
            building_id,
        )
        socketio.emit("buildings_update", buildings)
        return jsonify(building)
    return jsonify({"error": "Building not found"}), 404


# ============================================
# AGENTS API - For Screensaver Display
# ============================================

# Mock active agents data - in production, this would query the actual agent system
active_agents_data = [
    {
        "id": "agent-1",
        "name": "Straincellar Enricher",
        "status": "working",
        "task": "Processing strain 1,174 of 2,388",
        "progress": 49,
        "runtime": "2h 15m",
        "color": "#00d4ff",
    },
    {
        "id": "agent-2",
        "name": "Abledumb Synth",
        "status": "working",
        "task": "Building audio synthesis engine",
        "progress": 65,
        "runtime": "45m",
        "color": "#00ff88",
    },
    {
        "id": "agent-3",
        "name": "Math Research",
        "status": "idle",
        "task": "Waiting for next arXiv scan",
        "progress": 0,
        "runtime": "5m",
        "color": "#ffcc00",
    },
    {
        "id": "agent-4",
        "name": "Test Runner",
        "status": "completed",
        "task": "Paradise City tests complete",
        "progress": 100,
        "runtime": "3m",
        "color": "#a855f7",
    },
    {
        "id": "agent-5",
        "name": "Backend Builder",
        "status": "completed",
        "task": "Vitruvian API schemas done",
        "progress": 100,
        "runtime": "8m",
        "color": "#22d3ee",
    },
]

completed_tasks_count = 42


@app.route("/api/agents/active", methods=["GET"])
def get_active_agents():
    """Get list of active agents and their status for screensaver display"""
    return jsonify(
        {
            "agents": active_agents_data,
            "completed_tasks": completed_tasks_count,
            "timestamp": datetime.now().isoformat(),
        }
    )


@app.route("/api/agents/update", methods=["POST"])
def update_agent_status():
    """Update agent status (called by agent systems)"""
    global active_agents_data, completed_tasks_count
    data = request.json

    if data.get("type") == "agent_update":
        # Update existing agent or add new
        agent_id = data.get("agent_id")
        existing = next((a for a in active_agents_data if a["id"] == agent_id), None)

        if existing:
            existing.update(data.get("data", {}))
        else:
            active_agents_data.append(data.get("data", {}))

        # Notify screensaver clients
        socketio.emit("agents_update", active_agents_data)

    elif data.get("type") == "task_completed":
        completed_tasks_count += 1
        socketio.emit("tasks_update", {"completed": completed_tasks_count})

    return jsonify({"success": True})


# ============================================
# PROJECT HEALTH API
# ============================================

_project_health_cache = {"data": None, "timestamp": None}


def _get_project_health():
    """Get project health with caching"""
    from projects.health_dashboard import ProjectHealthMonitor

    # Check cache (30 second TTL)
    if _project_health_cache["timestamp"]:
        age = (datetime.now() - _project_health_cache["timestamp"]).total_seconds()
        if age < 30 and _project_health_cache["data"]:
            return _project_health_cache["data"]

    # Refresh cache
    monitor = ProjectHealthMonitor()
    monitor.check_all()

    data = {"summary": monitor.get_summary(), "projects": [p.to_dict() for p in monitor.results]}

    _project_health_cache["data"] = data
    _project_health_cache["timestamp"] = datetime.now()

    return data


@app.route("/api/projects/health")
def get_projects_health():
    """Get health status of all projects"""
    try:
        data = _get_project_health()
        return jsonify(data)
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/projects/health/summary")
def get_projects_health_summary():
    """Get summary of project health"""
    try:
        data = _get_project_health()
        return jsonify(data["summary"])
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/projects/health/trend")
def get_projects_health_trend():
    """Get health trend over time"""
    from projects.health_dashboard import ProjectHealthMonitor

    days = request.args.get("days", 7, type=int)

    try:
        monitor = ProjectHealthMonitor()
        trend = monitor.load_trend(days=days)
        return jsonify({"days": days, "trend": trend})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/projects/health/refresh", methods=["POST"])
def refresh_projects_health():
    """Force refresh of project health data"""
    _project_health_cache["data"] = None
    _project_health_cache["timestamp"] = None

    try:
        data = _get_project_health()
        return jsonify(data)
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# ============================================
# SOCKET.IO EVENTS
# ============================================


@socketio.on("connect")
def handle_connect():
    print(f"Client connected: {request.sid}")

    # Include project health in init data if available
    init_data = {
        "city_state": city_state,
        "buildings": buildings,
        "directives": directives,
        "events": events_log[:20],
        "swarm": swarm_control,
        "overrides": overrides,
    }

    try:
        health_data = _get_project_health()
        init_data["project_health"] = health_data
    except Exception as e:
        print(f"Could not load project health: {e}")

    emit("init_data", init_data)


@socketio.on("disconnect")
def handle_disconnect():
    print(f"Client disconnected: {request.sid}")


@socketio.on("ping")
def handle_ping():
    emit("pong", {"timestamp": datetime.now().isoformat()})


# ============================================
# MONITORING INTEGRATION
# ============================================

try:
    from monitoring.dashboard_api import register_monitoring_routes

    register_monitoring_routes(app)
except ImportError as e:
    print(f"Note: Monitoring dashboard not available: {e}")

# ============================================
# MAIN
# ============================================

if __name__ == "__main__":
    socketio.run(app, host="0.0.0.0", port=5000, debug=True, allow_unsafe_werkzeug=True)
