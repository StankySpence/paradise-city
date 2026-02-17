import SwiftUI

// MARK: - Agents View
struct AgentsView: View {
    let agents: [AgentActivity]
    let theme: Theme
    
    var body: some View {
        GlassCard(theme: theme) {
            VStack(alignment: .leading, spacing: 12) {
                // Header
                HStack {
                    Image(systemName: "cpu.fill")
                        .foregroundColor(theme.primary)
                    
                    Text("AGENT ACTIVITY")
                        .font(.system(.headline, design: .monospaced))
                        .foregroundColor(.secondaryText)
                    
                    Spacer()
                    
                    // Active count
                    Text("\(agents.count) ACTIVE")
                        .font(.system(.caption, design: .monospaced))
                        .foregroundColor(theme.primary)
                }
                
                Divider()
                    .background(Color.gridLine)
                
                // Agents list
                if agents.isEmpty {
                    HStack {
                        Spacer()
                        Text("NO ACTIVE AGENTS")
                            .font(.system(.caption, design: .monospaced))
                            .foregroundColor(.tertiaryText)
                            .padding(.vertical, 20)
                        Spacer()
                    }
                } else {
                    ScrollView(.horizontal, showsIndicators: false) {
                        HStack(spacing: 12) {
                            ForEach(agents) { agent in
                                AgentCard(agent: agent, theme: theme)
                            }
                        }
                        .padding(4)
                    }
                }
            }
            .padding()
        }
    }
}

// MARK: - Agent Card
struct AgentCard: View {
    let agent: AgentActivity
    let theme: Theme
    
    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            // Header
            HStack {
                Image(systemName: agent.type.icon)
                    .font(.title3)
                    .foregroundColor(statusColor)
                
                Spacer()
                
                // Status dot
                Circle()
                    .fill(statusColor)
                    .frame(width: 8, height: 8)
                    .shadow(color: statusColor.opacity(0.5), radius: 4)
            }
            
            // Name
            Text(agent.name)
                .font(.system(.caption, design: .monospaced))
                .foregroundColor(.primaryText)
                .lineLimit(1)
            
            // Type
            Text(agent.type.rawValue.uppercased())
                .font(.system(.caption2, design: .monospaced))
                .foregroundColor(.tertiaryText)
            
            // Current task
            if let task = agent.currentTask {
                HStack(spacing: 4) {
                    Image(systemName: "play.fill")
                        .font(.caption2)
                    Text(task)
                        .lineLimit(1)
                }
                .font(.system(.caption2, design: .monospaced))
                .foregroundColor(theme.primary)
            }
            
            // Last seen
            HStack(spacing: 4) {
                Image(systemName: "clock")
                    .font(.caption2)
                Text(timeAgo(from: agent.lastSeen))
            }
            .font(.system(.caption2, design: .monospaced))
            .foregroundColor(.tertiaryText)
        }
        .padding(12)
        .frame(width: 160)
        .background(
            RoundedRectangle(cornerRadius: 8)
                .fill(Color.cardBackgroundLight.opacity(0.5))
                .overlay(
                    RoundedRectangle(cornerRadius: 8)
                        .stroke(statusColor.opacity(0.3), lineWidth: 1)
                )
        )
    }
    
    private var statusColor: Color {
        switch agent.status {
        case .active:
            return .statusOnline
        case .idle:
            return .statusMaintenance
        case .busy:
            return theme.primary
        case .offline:
            return .statusOffline
        }
    }
    
    private func timeAgo(from date: Date) -> String {
        let formatter = RelativeDateTimeFormatter()
        formatter.unitsStyle = .abbreviated
        return formatter.localizedString(for: date, relativeTo: Date())
    }
}

// MARK: - Events View
struct EventsView: View {
    let events: [ParadiseEvent]
    let theme: Theme
    
    var body: some View {
        GlassCard(theme: theme) {
            VStack(alignment: .leading, spacing: 12) {
                // Header
                HStack {
                    Image(systemName: "bolt.fill")
                        .foregroundColor(theme.primary)
                    
                    Text("EVENT LOG")
                        .font(.system(.headline, design: .monospaced))
                        .foregroundColor(.secondaryText)
                    
                    Spacer()
                }
                
                Divider()
                    .background(Color.gridLine)
                
                // Events list
                if events.isEmpty {
                    HStack {
                        Spacer()
                        Text("NO RECENT EVENTS")
                            .font(.system(.caption, design: .monospaced))
                            .foregroundColor(.tertiaryText)
                            .padding(.vertical, 20)
                        Spacer()
                    }
                } else {
                    ScrollView(.vertical, showsIndicators: false) {
                        VStack(spacing: 8) {
                            ForEach(events) { event in
                                EventRow(event: event, theme: theme)
                            }
                        }
                        .padding(4)
                    }
                }
            }
            .padding()
        }
    }
}

// MARK: - Event Row
struct EventRow: View {
    let event: ParadiseEvent
    let theme: Theme
    
    var body: some View {
        HStack(spacing: 10) {
            // Severity icon
            Image(systemName: event.severity.icon)
                .font(.system(size: 14))
                .foregroundColor(severityColor)
                .frame(width: 24, height: 24)
                .background(
                    Circle()
                        .fill(severityColor.opacity(0.1))
                )
            
            VStack(alignment: .leading, spacing: 2) {
                // Title
                Text(event.title)
                    .font(.system(.caption, design: .monospaced))
                    .foregroundColor(.primaryText)
                    .lineLimit(1)
                
                // Description
                Text(event.description)
                    .font(.system(.caption2, design: .monospaced))
                    .foregroundColor(.tertiaryText)
                    .lineLimit(2)
                
                // Timestamp and source
                HStack {
                    Text(timeAgo(from: event.timestamp))
                        .font(.system(.caption2, design: .monospaced))
                    
                    Text("•")
                        .foregroundColor(.tertiaryText)
                    
                    Text(event.source)
                        .font(.system(.caption2, design: .monospaced))
                        .foregroundColor(theme.secondary)
                }
            }
            
            Spacer()
        }
        .padding(10)
        .background(
            RoundedRectangle(cornerRadius: 6)
                .fill(Color.cardBackgroundLight.opacity(0.3))
                .overlay(
                    RoundedRectangle(cornerRadius: 6)
                        .stroke(severityColor.opacity(0.2), lineWidth: 1)
                )
        )
    }
    
    private var severityColor: Color {
        switch event.severity {
        case .info:
            return theme.primary
        case .warning:
            return .statusMaintenance
        case .critical:
            return .statusAlert
        case .success:
            return .statusOnline
        }
    }
    
    private func timeAgo(from date: Date) -> String {
        let formatter = RelativeDateTimeFormatter()
        formatter.unitsStyle = .abbreviated
        return formatter.localizedString(for: date, relativeTo: Date())
    }
}
