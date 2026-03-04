"""
Paradise City Production Dashboard
Real data from actual building sources
"""

import json
import sys
from pathlib import Path

from flask import Flask, jsonify, render_template, request
from flask_cors import CORS

# Import real status API
sys.path.insert(0, str(Path(__file__).parent))
from building_status import get_all_buildings_status, init_db

app = Flask(__name__, template_folder="templates")
CORS(app)

# Initialize database on startup
init_db()


@app.route("/")
def index():
    """Main dashboard page."""
    buildings = get_all_buildings_status()
    return render_template("production_dashboard.html", buildings=buildings)


@app.route("/api/status")
def api_status():
    """API status endpoint."""
    return jsonify({
        "status": "operational",
        "timestamp": str(Path(__file__).stat().st_mtime),
        "data_source": "production",
    })


@app.route("/api/buildings")
def api_buildings():
    """Get real building status from database."""
    buildings = get_all_buildings_status()
    return jsonify(buildings)


@app.route("/api/buildings/<building_id>")
def api_building_detail(building_id: str):
    """Get specific building details."""
    buildings = get_all_buildings_status()
    if building_id in buildings:
        return jsonify(buildings[building_id])
    return jsonify({"error": "Building not found"}), 404


@app.route("/api/metrics")
def api_metrics():
    """Get aggregate metrics."""
    buildings = get_all_buildings_status()
    
    total_active = sum(1 for b in buildings.values() if b["status"] == "online")
    avg_health = sum(b["health"] for b in buildings.values()) / len(buildings)
    
    # Get active tickets from factory
    factory_active = buildings.get("factory", {}).get("metrics", {}).get("active_tickets", 0)
    
    # Get directives count
    directives = buildings.get("control_tower", {}).get("metrics", {}).get("directives_issued", 0)
    
    return jsonify({
        "total_buildings": len(buildings),
        "active_buildings": total_active,
        "average_health": round(avg_health, 1),
        "active_tickets": factory_active,
        "pending_directives": directives,
    })


if __name__ == "__main__":
    print("🚀 Paradise City Production Dashboard")
    print("📊 Real data from database sources")
    print("🔗 http://localhost:5000")
    app.run(host="0.0.0.0", port=5000, debug=True)
