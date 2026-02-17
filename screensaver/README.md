# Paradise City Mission Control Screen Saver

A native macOS screen saver that displays Paradise City status in a full-screen JARVIS-style aesthetic.

![Version](https://img.shields.io/badge/version-1.0.0-blue)
![macOS](https://img.shields.io/badge/macOS-12.0+-brightgreen)
![Swift](https://img.shields.io/badge/Swift-5.7-orange)

## Features

🌃 **JARVIS-Style Visual Design**
- Full-screen dark mode (#0a0a0f)
- Glass card aesthetic with backdrop blur
- Premium Bloomberg terminal-inspired UI
- Animated grid overlay and scan lines
- Glowing accent colors (cyan/green/purple/amber)

🏢 **Real-Time City Status**
- All 9 building status (Factory, Library, Museum, etc.)
- Live agent activity (swarms, sub-agents, workers)
- Recent events and alerts
- System health monitoring (uptime, CPU, memory)
- Large digital clock display

🌐 **Multiple Data Sources**
- REST API polling (configurable interval)
- WebSocket for real-time updates
- Local filesystem cache for offline viewing
- Auto-reconnect on connection loss

⚙️ **Fully Configurable**
- Settings panel with all options
- Color theme selection
- Module visibility toggles
- Building selection
- Update frequency
- Idle timeout settings

## Installation

### Quick Install (Recommended)

```bash
# Navigate to the project directory
cd ~/DEV/paradise-city/screensaver

# Build the screen saver
make build

# Install to system
make install
```

### Manual Install

1. Open the project in Xcode:
   ```bash
   open ParadiseCityScreenSaver.xcodeproj
   ```

2. Build the project (⌘+B)

3. Copy the built `.saver` bundle to your screen savers folder:
   ```bash
   cp -R build/ParadiseCity.saver ~/Library/Screen\ Savers/
   ```

4. Open System Settings → Lock Screen and select "Paradise City Mission Control"

## Configuration

1. Open System Settings → Lock Screen
2. Select "Paradise City Mission Control"
3. Click "Options..." to configure:

### Connection Settings
- **API Endpoint**: URL of your Paradise City API
- **Update Interval**: How often to poll for data (5s - 1min)
- **WebSocket**: Enable real-time updates
- **Offline Cache**: Cache data for offline viewing

### Display Settings
- **Color Theme**: Cyan (JARVIS), Green (Matrix), Purple (Neon), Amber (Terminal)
- **Visible Modules**: Toggle Clock, Buildings, Agents, Events, System Health

### Building Selection
- Choose which buildings to display in the grid

## API Endpoints

The screen saver expects the following API endpoints:

```
GET /api/buildings     → Array of building objects
GET /api/agents        → Array of agent activity objects
GET /api/events        → Array of event objects
GET /api/health        → System health object
WS  /api/ws            → WebSocket for real-time updates
```

### Example Building Object
```json
{
  "id": "factory-01",
  "name": "Main Factory",
  "type": "factory",
  "status": "online",
  "occupancy": 42,
  "capacity": 100,
  "lastActivity": "2024-01-15T10:30:00Z",
  "description": "Primary manufacturing facility"
}
```

## Project Structure

```
ParadiseCityScreenSaver/
├── Models/
│   ├── DataModels.swift      # Building, Agent, Event, Health models
│   └── Settings.swift        # User preferences
├── Views/
│   ├── MissionControlView.swift    # Main screen saver view
│   ├── SidebarViews.swift          # Clock & system health
│   ├── BuildingsView.swift         # Building grid
│   ├── AgentsEventsView.swift      # Agents & events
│   ├── GlassCard.swift             # UI components
│   ├── Theme.swift                 # Color definitions
│   └── SettingsView.swift          # Configuration panel
├── Networking/
│   └── ParadiseCityAPI.swift # API client & WebSocket
├── Utils/
│   └── CacheManager.swift    # Local caching
└── ParadiseCityView.swift    # ScreenSaverView subclass
```

## Building from Source

### Requirements
- macOS 12.0+
- Xcode 14.0+
- Swift 5.7+

### Build Commands

```bash
# Build only
make build

# Build and install
make install

# Clean build artifacts
make clean

# Uninstall
make uninstall
```

## Troubleshooting

### Screen saver not appearing in System Settings
- Make sure the `.saver` bundle is copied to `~/Library/Screen Savers/`
- Try logging out and back in
- Check Console app for error messages

### Connection issues
- Verify the API endpoint URL in settings
- Check network connectivity
- Ensure the Paradise City API is running
- Check firewall settings

### Performance issues
- Increase the update interval (less frequent updates)
- Disable some modules in settings
- Disable WebSocket if not needed

## License

MIT License - See LICENSE file for details

## Credits

Designed and built for Paradise City 🏙️
