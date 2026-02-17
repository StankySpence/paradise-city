# 🏙️ Paradise City Mayor Dashboard

A real-time web dashboard for managing Paradise City - featuring building status monitoring, directive management, event logging, swarm control, and manual overrides.

![Dashboard Preview](preview.png)

## Features

### 1. Real-Time Building Status View
- Grid view of all city buildings
- Health indicators with color-coded status
- Live updates via WebSocket
- Building detail modals with full metrics
- Click any building for details, repair, or power toggle

### 2. Active Directives Panel
- View all active city directives
- Priority-based color coding (Critical, High, Medium, Low)
- Cancel directives
- Real-time updates

### 3. Event Stream/Log Viewer
- Live event feed with timestamps
- Color-coded by severity (Critical, Warning, Success, Info)
- Pause/resume event stream
- Clear event log

### 4. Directive Issuer Form
- Issue new directives directly from dashboard
- Select type (Emergency, Maintenance, Environmental, etc.)
- Set priority levels
- Target specific buildings

### 5. Building Health Metrics
- Doughnut chart showing all building health
- Average health, critical count, offline count
- Real-time chart updates

### 6. Swarm/Spawn Control
- Drone and bot deployment status
- Toggle auto-spawn
- Maintenance mode control
- Patrol intensity settings
- Quick actions: Deploy Drones, Recall All, Emergency Deploy

### 7. Manual Override Controls
- Emergency Lockdown
- Power Rationing
- Water Rationing
- Traffic Manual Override
- Visual status indicators

## Tech Stack

- **Backend**: Flask + Flask-SocketIO
- **Frontend**: Vanilla HTML/JS + Chart.js
- **Real-time**: WebSocket (Socket.IO)
- **Styling**: Custom CSS with cyberpunk/city management theme
- **Fonts**: Rajdhani, Share Tech Mono

## Quick Start

```bash
# Navigate to project
cd ~/DEV/paradise-city

# Activate virtual environment
source venv/bin/activate

# Run the server
python app.py

# Open browser to http://localhost:5000
```

Or use the startup script:

```bash
./start.sh
```

## API Endpoints

### City State
- `GET /api/city/state` - Get overall city statistics

### Buildings
- `GET /api/buildings` - List all buildings
- `GET /api/buildings/<id>` - Get specific building
- `POST /api/buildings/<id>/toggle` - Toggle building power
- `POST /api/buildings/<id>/repair` - Repair building

### Directives
- `GET /api/directives` - List all directives
- `POST /api/directives` - Create new directive
- `POST /api/directives/<id>/cancel` - Cancel directive

### Events
- `GET /api/events?limit=50` - Get event log

### Swarm Control
- `GET /api/swarm/status` - Get swarm status
- `POST /api/swarm/control` - Update swarm settings

### Overrides
- `GET /api/overrides` - Get override states
- `POST /api/overrides` - Update overrides

## WebSocket Events

**Client → Server:**
- `ping` - Request pong response

**Server → Client:**
- `init_data` - Initial state on connect
- `buildings_update` - Building data changed
- `city_state_update` - City statistics changed
- `directives_update` - Directives list changed
- `new_event` - New event occurred
- `swarm_update` - Swarm status changed
- `overrides_update` - Override states changed
- `pong` - Ping response

## Buildings Included

| Building | Type | Status |
|----------|------|--------|
| City Hall | Government | Online |
| Power Plant Alpha | Power | Online (Maintenance Due) |
| Power Plant Beta | Power | Online |
| Water Treatment Facility | Water | Online |
| Central Hospital | Healthcare | Online |
| Police Headquarters | Security | Online |
| Fire Station #1 | Emergency | Online |
| North Residential | Residential | Online (Power Fluctuation) |
| South Residential | Residential | Online |
| Industrial Zone | Industrial | Warning (High Pollution) |
| Paradise Tech Hub | Commercial | Online |
| Paradise Mall | Commercial | Online |
| Paradise Stadium | Entertainment | Offline (System Failure) |

## License

MIT - Built for managing Paradise City 🌆
