import SwiftUI

// MARK: - Sidebar View (Clock & System Health)
struct SidebarView: View {
    @ObservedObject var viewModel: ParadiseCityViewModel
    let theme: Theme
    let width: CGFloat
    
    var body: some View {
        VStack(spacing: 20) {
            if ScreenSaverSettings.shared.showClock {
                ClockView(time: viewModel.currentTime, theme: theme)
            }
            
            if ScreenSaverSettings.shared.showSystemHealth {
                SystemHealthView(health: viewModel.systemHealth, theme: theme)
            }
            
            Spacer()
        }
    }
}

// MARK: - Clock View
struct ClockView: View {
    let time: Date
    let theme: Theme
    
    private var timeFormatter: DateFormatter {
        let formatter = DateFormatter()
        formatter.dateFormat = "HH:mm"
        return formatter
    }
    
    private var secondsFormatter: DateFormatter {
        let formatter = DateFormatter()
        formatter.dateFormat = ":ss"
        return formatter
    }
    
    private var dateFormatter: DateFormatter {
        let formatter = DateFormatter()
        formatter.dateFormat = "EEEE, MMMM d"
        return formatter
    }
    
    var body: some View {
        GlassCard(theme: theme) {
            VStack(spacing: 16) {
                // Main time display
                HStack(alignment: .firstTextBaseline, spacing: 0) {
                    Text(timeFormatter.string(from: time))
                        .font(.system(size: 64, weight: .light, design: .monospaced))
                        .foregroundColor(.primaryText)
                    
                    Text(secondsFormatter.string(from: time))
                        .font(.system(size: 32, weight: .light, design: .monospaced))
                        .foregroundColor(theme.primary)
                }
                
                // Date
                Text(dateFormatter.string(from: time).uppercased())
                    .font(.system(.headline, design: .monospaced))
                    .foregroundColor(.secondaryText)
                    .tracking(2)
                
                Divider()
                    .background(Color.gridLine)
                
                // Time zone
                HStack {
                    Image(systemName: "globe")
                        .foregroundColor(theme.primary)
                    Text(TimeZone.current.identifier.replacingOccurrences(of: "_", with: " "))
                        .font(.system(.caption, design: .monospaced))
                        .foregroundColor(.tertiaryText)
                }
            }
            .padding()
        }
    }
}

// MARK: - System Health View
struct SystemHealthView: View {
    let health: SystemHealth?
    let theme: Theme
    
    var body: some View {
        GlassCard(theme: theme) {
            VStack(alignment: .leading, spacing: 16) {
                // Header
                HStack {
                    Image(systemName: "server.rack")
                        .foregroundColor(theme.primary)
                    
                    Text("SYSTEM HEALTH")
                        .font(.system(.headline, design: .monospaced))
                        .foregroundColor(.secondaryText)
                    
                    Spacer()
                }
                
                if let health = health {
                    // Uptime
                    HealthMetric(
                        icon: "clock.arrow.circlepath",
                        label: "UPTIME",
                        value: health.uptimeFormatted,
                        theme: theme
                    )
                    
                    // Connections
                    HealthMetric(
                        icon: "link",
                        label: "CONNECTIONS",
                        value: "\(health.connections)",
                        theme: theme
                    )
                    
                    // CPU Usage
                    HealthBar(
                        label: "CPU",
                        value: health.cpuUsage,
                        theme: theme
                    )
                    
                    // Memory Usage
                    HealthBar(
                        label: "MEMORY",
                        value: health.memoryUsage,
                        theme: theme
                    )
                    
                    // Network status
                    HStack {
                        Text("NETWORK")
                            .font(.system(.caption, design: .monospaced))
                            .foregroundColor(.tertiaryText)
                        
                        Spacer()
                        
                        Circle()
                            .fill(Color.fromNetworkStatus(health.networkStatus))
                            .frame(width: 8, height: 8)
                        
                        Text(health.networkStatus.rawValue.uppercased())
                            .font(.system(.caption, design: .monospaced))
                            .foregroundColor(Color.fromNetworkStatus(health.networkStatus))
                    }
                } else {
                    // No data state
                    HStack {
                        Spacer()
                        VStack(spacing: 8) {
                            ProgressView()
                                .progressViewStyle(CircularProgressViewStyle(tint: theme.primary))
                            Text("LOADING...")
                                .font(.system(.caption, design: .monospaced))
                                .foregroundColor(.tertiaryText)
                        }
                        Spacer()
                    }
                    .padding(.vertical, 20)
                }
            }
            .padding()
        }
    }
}

// MARK: - Health Metric
struct HealthMetric: View {
    let icon: String
    let label: String
    let value: String
    let theme: Theme
    
    var body: some View {
        HStack {
            Image(systemName: icon)
                .foregroundColor(theme.secondary)
                .frame(width: 20)
            
            Text(label)
                .font(.system(.caption, design: .monospaced))
                .foregroundColor(.tertiaryText)
            
            Spacer()
            
            Text(value)
                .font(.system(.caption, design: .monospaced))
                .foregroundColor(.primaryText)
                .fontWeight(.medium)
        }
    }
}

// MARK: - Health Bar
struct HealthBar: View {
    let label: String
    let value: Double
    let theme: Theme
    
    var body: some View {
        VStack(alignment: .leading, spacing: 4) {
            HStack {
                Text(label)
                    .font(.system(.caption, design: .monospaced))
                    .foregroundColor(.tertiaryText)
                
                Spacer()
                
                Text("\(Int(value * 100))%")
                    .font(.system(.caption, design: .monospaced))
                    .foregroundColor(barColor)
            }
            
            GeometryReader { geometry in
                ZStack(alignment: .leading) {
                    // Background
                    RoundedRectangle(cornerRadius: 2)
                        .fill(Color.white.opacity(0.1))
                        .frame(height: 4)
                    
                    // Fill
                    RoundedRectangle(cornerRadius: 2)
                        .fill(barColor)
                        .frame(width: geometry.size.width * CGFloat(value), height: 4)
                }
            }
            .frame(height: 4)
        }
    }
    
    private var barColor: Color {
        if value < 0.5 {
            return .statusOnline
        } else if value < 0.8 {
            return .statusMaintenance
        } else {
            return .statusAlert
        }
    }
}

// MARK: - Color Extension for Network Status
extension Color {
    static func fromNetworkStatus(_ status: NetworkStatus) -> Color {
        switch status {
        case .connected:
            return .statusOnline
        case .degraded:
            return .statusMaintenance
        case .disconnected:
            return .statusOffline
        }
    }
}
