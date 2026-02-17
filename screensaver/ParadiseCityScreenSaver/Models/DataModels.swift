import Foundation

// MARK: - Building Model
struct Building: Codable, Identifiable, Equatable {
    let id: String
    let name: String
    let type: BuildingType
    let status: BuildingStatus
    let occupancy: Int
    let capacity: Int
    let lastActivity: Date?
    let description: String
    
    var occupancyPercentage: Double {
        guard capacity > 0 else { return 0 }
        return Double(occupancy) / Double(capacity)
    }
}

enum BuildingType: String, Codable, CaseIterable {
    case factory = "Factory"
    case library = "Library"
    case museum = "Museum"
    case laboratory = "Laboratory"
    case workshop = "Workshop"
    case observatory = "Observatory"
    case garden = "Garden"
    case marketplace = "Marketplace"
    case residence = "Residence"
    
    var icon: String {
        switch self {
        case .factory: return "gearshape.2.fill"
        case .library: return "books.vertical.fill"
        case .museum: return "building.columns.fill"
        case .laboratory: return "flask.fill"
        case .workshop: return "hammer.fill"
        case .observatory: return "telescope.fill"
        case .garden: return "leaf.fill"
        case .marketplace: return "cart.fill"
        case .residence: return "house.fill"
        }
    }
}

enum BuildingStatus: String, Codable {
    case online = "online"
    case maintenance = "maintenance"
    case offline = "offline"
    case alert = "alert"
    
    var color: String {
        switch self {
        case .online: return "statusOnline"
        case .maintenance: return "statusMaintenance"
        case .offline: return "statusOffline"
        case .alert: return "statusAlert"
        }
    }
}

// MARK: - Agent Activity Model
struct AgentActivity: Codable, Identifiable, Equatable {
    let id: String
    let name: String
    let type: AgentType
    let status: AgentStatus
    let currentTask: String?
    let lastSeen: Date
    let location: String?
}

enum AgentType: String, Codable {
    case swarm = "swarm"
    case subAgent = "sub_agent"
    case worker = "worker"
    case guardian = "guardian"
    
    var icon: String {
        switch self {
        case .swarm: return "ant.fill"
        case .subAgent: return "cpu.fill"
        case .worker: return "person.fill"
        case .guardian: return "shield.fill"
        }
    }
}

enum AgentStatus: String, Codable {
    case active = "active"
    case idle = "idle"
    case busy = "busy"
    case offline = "offline"
    
    var color: String {
        switch self {
        case .active: return "statusOnline"
        case .idle: return "statusMaintenance"
        case .busy: return "statusAlert"
        case .offline: return "statusOffline"
        }
    }
}

// MARK: - Event Model
struct ParadiseEvent: Codable, Identifiable, Equatable {
    let id: String
    let title: String
    let description: String
    let severity: EventSeverity
    let timestamp: Date
    let source: String
}

enum EventSeverity: String, Codable {
    case info = "info"
    case warning = "warning"
    case critical = "critical"
    case success = "success"
    
    var color: String {
        switch self {
        case .info: return "accentPrimary"
        case .warning: return "statusMaintenance"
        case .critical: return "statusAlert"
        case .success: return "statusOnline"
        }
    }
    
    var icon: String {
        switch self {
        case .info: return "info.circle.fill"
        case .warning: return "exclamationmark.triangle.fill"
        case .critical: return "exclamationmark.octagon.fill"
        case .success: return "checkmark.circle.fill"
        }
    }
}

// MARK: - System Health Model
struct SystemHealth: Codable, Equatable {
    let uptime: TimeInterval
    let connections: Int
    let cpuUsage: Double
    let memoryUsage: Double
    let networkStatus: NetworkStatus
    let lastUpdate: Date
    
    var uptimeFormatted: String {
        let hours = Int(uptime) / 3600
        let minutes = (Int(uptime) % 3600) / 60
        if hours > 24 {
            let days = hours / 24
            return "\(days)d \(hours % 24)h"
        }
        return "\(hours)h \(minutes)m"
    }
}

enum NetworkStatus: String, Codable {
    case connected = "connected"
    case degraded = "degraded"
    case disconnected = "disconnected"
    
    var color: String {
        switch self {
        case .connected: return "statusOnline"
        case .degraded: return "statusMaintenance"
        case .disconnected: return "statusOffline"
        }
    }
}

// MARK: - API Response Models
struct BuildingsResponse: Codable {
    let buildings: [Building]
    let timestamp: Date
}

struct AgentsResponse: Codable {
    let agents: [AgentActivity]
    let activeCount: Int
    let timestamp: Date
}

struct EventsResponse: Codable {
    let events: [ParadiseEvent]
    let timestamp: Date
}

struct HealthResponse: Codable {
    let health: SystemHealth
    let timestamp: Date
}

// MARK: - Combined City Status
struct CityStatus: Equatable {
    var buildings: [Building] = []
    var agents: [AgentActivity] = []
    var events: [ParadiseEvent] = []
    var health: SystemHealth?
    var lastUpdate: Date = Date()
    var isConnected: Bool = false
}
