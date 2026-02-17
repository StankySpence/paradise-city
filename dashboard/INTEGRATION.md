# Paradise City Dashboard Integration

This dashboard connects to the Paradise City Flask backend to display real-time building status.

## Architecture

```
┌─────────────────┐      HTTP/WebSocket      ┌──────────────────┐
│  Next.js        │  ◄────────────────────►  │  Flask Backend   │
│  Dashboard      │    /api/buildings        │  (real_dashboard.py)
│  (Port 3000)    │    /api/events           │  (Port 5000)     │
│                 │    /api/status           │                  │
└─────────────────┘    Socket.IO             └──────────────────┘
```

## Setup

1. Start the Flask backend:
   ```bash
   cd ~/DEV/paradise-city
   python3 real_dashboard.py
   ```

2. Start the Next.js dashboard:
   ```bash
   cd ~/DEV/paradise-city/dashboard
   npm run dev
   ```

3. Open http://localhost:3000

## Environment Variables

Copy `.env.example` to `.env.local` and adjust:

- `FLASK_BACKEND_URL` - URL of the Flask backend (default: http://localhost:5000)
- `NEXT_PUBLIC_FLASK_WS_URL` - WebSocket URL for Socket.IO
- `AGENT_WORKSPACE` - Path to agent workspace

## Features

### Real-time Updates
- Socket.IO connection for live building status
- Automatic fallback to polling when WebSocket unavailable
- Connection status indicator

### Error Handling
- Graceful degradation when backend is offline
- Retry with exponential backoff
- Offline building placeholders

### Building Status
- Factory: Task orchestration
- Library: Research and knowledge
- Immigration: Multi-agent swarms
- Control Tower: Directives and governance
- Test Track: Validation and testing
- Repair Shop: Debugging
- Museum: Documentation
- Memory: Knowledge persistence
- Notifications: Alerts

## API Routes

### `/api/buildings`
Returns status of all Paradise City buildings.

### `/api/events`
Returns recent events from the event log.

### `/api/status`
Returns overall system status.

## WebSocket Events

The dashboard connects to Flask-SocketIO and listens for:
- `buildings_update` - Building status changes
- `new_event` - New system events
- `city_state_update` - Overall city state changes

## Troubleshooting

### Backend not responding
- Ensure Flask backend is running on port 5000
- Check `FLASK_BACKEND_URL` environment variable
- Dashboard will show "POLLING" mode and retry automatically

### WebSocket connection failed
- Falls back to HTTP polling automatically
- Shows warning banner with reconnect option
- Data still updates every 5 seconds via polling

### No buildings showing
- Check browser console for errors
- Verify `/api/buildings` returns data
- Ensure Flask backend has building data configured
