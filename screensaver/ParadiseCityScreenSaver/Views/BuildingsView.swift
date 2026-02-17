import SwiftUI

// MARK: - Buildings View
struct BuildingsView: View {
    let buildings: [Building]
    let theme: Theme
    
    var body: some View {
        GlassCard(theme: theme) {
            VStack(alignment: .leading, spacing: 16) {
                // Header
                HStack {
                    Image(systemName: "building.2.fill")
                        .foregroundColor(theme.primary)
                    
                    Text("CITY FACILITIES")
                        .font(.system(.headline, design: .monospaced))
                        .foregroundColor(.secondaryText)
                    
                    Spacer()
                    
                    // Online count
                    let onlineCount = buildings.filter { $0.status == .online }.count
                    Text("\(onlineCount)/\(buildings.count) ONLINE")
                        .font(.system(.caption, design: .monospaced))
                        .foregroundColor(.statusOnline)
                }
                
                Divider()
                    .background(Color.gridLine)
                
                // Buildings grid
                if buildings.isEmpty {
                    EmptyStateView(message: "NO BUILDINGS DATA", theme: theme)
                } else {
                    ScrollView(.vertical, showsIndicators: false) {
                        LazyVGrid(
                            columns: [
                                GridItem(.flexible(), spacing: 12),
                                GridItem(.flexible(), spacing: 12),
                                GridItem(.flexible(), spacing: 12)
                            ],
                            spacing: 12
                        ) {
                            ForEach(buildings) { building in
                                BuildingCard(building: building, theme: theme)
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

// MARK: - Building Card
struct BuildingCard: View {
    let building: Building
    let theme: Theme
    
    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            // Header with icon and status
            HStack {
                Image(systemName: building.type.icon)
                    .font(.title3)
                    .foregroundColor(statusColor)
                    .frame(width: 32, height: 32)
                    .background(
                        Circle()
                            .fill(statusColor.opacity(0.1))
                    )
                
                Spacer()
                
                // Status indicator
                Circle()
                    .fill(statusColor)
                    .frame(width: 8, height: 8)
                    .shadow(color: statusColor.opacity(0.5), radius: 4)
            }
            
            // Building name
            Text(building.name)
                .font(.system(.caption, design: .monospaced))
                .foregroundColor(.primaryText)
                .lineLimit(1)
            
            // Occupancy bar
            GeometryReader { geometry in
                ZStack(alignment: .leading) {
                    // Background
                    RoundedRectangle(cornerRadius: 2)
                        .fill(Color.white.opacity(0.1))
                        .frame(height: 3)
                    
                    // Fill
                    RoundedRectangle(cornerRadius: 2)
                        .fill(occupancyColor)
                        .frame(width: geometry.size.width * CGFloat(building.occupancyPercentage), height: 3)
                }
            }
            .frame(height: 3)
            
            // Occupancy text
            HStack {
                Text("\(building.occupancy)/\(building.capacity)")
                    .font(.system(.caption2, design: .monospaced))
                    .foregroundColor(.tertiaryText)
                
                Spacer()
                
                Text("\(Int(building.occupancyPercentage * 100))%")
                    .font(.system(.caption2, design: .monospaced))
                    .foregroundColor(occupancyColor)
            }
        }
        .padding(12)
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
        switch building.status {
        case .online:
            return .statusOnline
        case .maintenance:
            return .statusMaintenance
        case .offline:
            return .statusOffline
        case .alert:
            return .statusAlert
        }
    }
    
    private var occupancyColor: Color {
        let pct = building.occupancyPercentage
        if pct < 0.5 {
            return theme.primary
        } else if pct < 0.8 {
            return .statusMaintenance
        } else {
            return .statusAlert
        }
    }
}

// MARK: - Empty State View
struct EmptyStateView: View {
    let message: String
    let theme: Theme
    
    var body: some View {
        HStack {
            Spacer()
            VStack(spacing: 12) {
                Image(systemName: "building.2")
                    .font(.largeTitle)
                    .foregroundColor(theme.secondary)
                
                Text(message)
                    .font(.system(.caption, design: .monospaced))
                    .foregroundColor(.tertiaryText)
            }
            .padding(.vertical, 40)
            Spacer()
        }
    }
}
