import SwiftUI

// MARK: - Main Mission Control View
struct MissionControlView: View {
    @StateObject var viewModel: ParadiseCityViewModel
    @StateObject private var settings = ScreenSaverSettings.shared
    
    var theme: Theme {
        Theme.from(settings.colorTheme)
    }
    
    var body: some View {
        GeometryReader { geometry in
            ZStack {
                // Background
                BackgroundView(theme: theme)
                
                // Grid overlay
                GridOverlayView(theme: theme)
                
                // Main content
                HStack(spacing: 0) {
                    // Left sidebar - Clock & System Health
                    if settings.showClock || settings.showSystemHealth {
                        SidebarView(viewModel: viewModel, theme: theme, width: geometry.size.width * 0.25)
                            .frame(width: geometry.size.width * 0.25)
                    }
                    
                    // Center - Buildings & Agents
                    VStack(spacing: 0) {
                        if settings.showBuildings {
                            BuildingsView(buildings: viewModel.filteredBuildings, theme: theme)
                                .frame(height: geometry.size.height * 0.6)
                        }
                        
                        if settings.showAgents {
                            AgentsView(agents: viewModel.activeAgents, theme: theme)
                                .frame(height: settings.showBuildings ? geometry.size.height * 0.4 : geometry.size.height)
                        }
                    }
                    .frame(width: settings.showEvents ? geometry.size.width * 0.5 : geometry.size.width * 0.75)
                    
                    // Right sidebar - Events
                    if settings.showEvents {
                        EventsView(events: viewModel.recentEvents, theme: theme)
                            .frame(width: geometry.size.width * 0.25)
                    }
                }
                .padding(30)
                
                // Top status bar
                VStack {
                    StatusBarView(viewModel: viewModel, theme: theme)
                    Spacer()
                }
                
                // Connection indicator
                if !viewModel.isConnected {
                    ConnectionLostView(theme: theme)
                }
            }
        }
        .background(Color.missionControlBackground)
        .foregroundColor(.primaryText)
        .font(.system(.body, design: .monospaced))
    }
}

// MARK: - Background View
struct BackgroundView: View {
    let theme: Theme
    
    var body: some View {
        ZStack {
            // Base gradient
            LinearGradient(
                gradient: Gradient(colors: [
                    Color.missionControlBackground,
                    Color.cardBackground,
                    Color.missionControlBackground
                ]),
                startPoint: .topLeading,
                endPoint: .bottomTrailing
            )
            
            // Radial glow effect
            RadialGradient(
                gradient: Gradient(colors: [
                    theme.glow.opacity(0.15),
                    Color.clear
                ]),
                center: .center,
                startRadius: 0,
                endRadius: 800
            )
        }
        .ignoresSafeArea()
    }
}

// MARK: - Grid Overlay
struct GridOverlayView: View {
    let theme: Theme
    
    var body: some View {
        Canvas { context, size in
            let gridSize: CGFloat = 50
            
            // Vertical lines
            for x in stride(from: 0, to: size.width, by: gridSize) {
                var path = Path()
                path.move(to: CGPoint(x: x, y: 0))
                path.addLine(to: CGPoint(x: x, y: size.height))
                context.stroke(path, with: .color(Color.gridLine), lineWidth: 0.5)
            }
            
            // Horizontal lines
            for y in stride(from: 0, to: size.height, by: gridSize) {
                var path = Path()
                path.move(to: CGPoint(x: 0, y: y))
                path.addLine(to: CGPoint(x: size.width, y: y))
                context.stroke(path, with: .color(Color.gridLine), lineWidth: 0.5)
            }
        }
        .ignoresSafeArea()
        .allowsHitTesting(false)
    }
}

// MARK: - Status Bar
struct StatusBarView: View {
    @ObservedObject var viewModel: ParadiseCityViewModel
    let theme: Theme
    
    var body: some View {
        HStack {
            // Logo
            HStack(spacing: 12) {
                Image(systemName: "building.2.fill")
                    .font(.title2)
                    .foregroundColor(theme.primary)
                
                VStack(alignment: .leading, spacing: 2) {
                    Text("PARADISE CITY")
                        .font(.system(.headline, design: .monospaced))
                        .fontWeight(.bold)
                    
                    Text("MISSION CONTROL")
                        .font(.system(.caption, design: .monospaced))
                        .foregroundColor(.secondaryText)
                }
            }
            
            Spacer()
            
            // Status indicators
            HStack(spacing: 20) {
                StatusIndicator(
                    label: "SYSTEM",
                    value: viewModel.isConnected ? "ONLINE" : "OFFLINE",
                    color: viewModel.isConnected ? Color.statusOnline : Color.statusOffline
                )
                
                StatusIndicator(
                    label: "LAST UPDATE",
                    value: viewModel.lastUpdateText.uppercased(),
                    color: .secondaryText
                )
                
                StatusIndicator(
                    label: "AGENTS",
                    value: "\(viewModel.activeAgents.count) ACTIVE",
                    color: theme.primary
                )
            }
        }
        .padding(.horizontal, 30)
        .padding(.vertical, 20)
        .background(
            GlassCard(theme: theme)
        )
    }
}

// MARK: - Status Indicator
struct StatusIndicator: View {
    let label: String
    let value: String
    let color: Color
    
    var body: some View {
        VStack(alignment: .trailing, spacing: 2) {
            Text(label)
                .font(.system(.caption2, design: .monospaced))
                .foregroundColor(.tertiaryText)
            
            Text(value)
                .font(.system(.caption, design: .monospaced))
                .foregroundColor(color)
                .fontWeight(.semibold)
        }
    }
}

// MARK: - Connection Lost View
struct ConnectionLostView: View {
    let theme: Theme
    
    var body: some View {
        VStack {
            Spacer()
            
            HStack(spacing: 12) {
                Image(systemName: "wifi.slash")
                    .font(.title)
                
                VStack(alignment: .leading) {
                    Text("CONNECTION LOST")
                        .font(.headline)
                    
                    Text("Attempting to reconnect...")
                        .font(.caption)
                        .foregroundColor(.secondaryText)
                }
            }
            .padding()
            .background(
                RoundedRectangle(cornerRadius: 8)
                    .fill(Color.statusOffline.opacity(0.2))
                    .overlay(
                        RoundedRectangle(cornerRadius: 8)
                            .stroke(Color.statusOffline, lineWidth: 1)
                    )
            )
            
            Spacer()
        }
        .transition(.opacity)
    }
}
