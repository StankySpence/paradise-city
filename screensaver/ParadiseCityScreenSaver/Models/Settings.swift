import Foundation
import Combine

// MARK: - Color Theme
enum ColorTheme: String, CaseIterable, Codable {
    case cyan = "cyan"
    case green = "green"
    case purple = "purple"
    case amber = "amber"
    
    var displayName: String {
        switch self {
        case .cyan: return "Cyan (JARVIS)"
        case .green: return "Green (Matrix)"
        case .purple: return "Purple (Neon)"
        case .amber: return "Amber (Terminal)"
        }
    }
    
    var primaryColor: String {
        switch self {
        case .cyan: return "accentCyan"
        case .green: return "accentGreen"
        case .purple: return "accentPurple"
        case .amber: return "accentAmber"
        }
    }
    
    var secondaryColor: String {
        switch self {
        case .cyan: return "secondaryCyan"
        case .green: return "secondaryGreen"
        case .purple: return "secondaryPurple"
        case .amber: return "secondaryAmber"
        }
    }
}

// MARK: - Screen Saver Settings
class ScreenSaverSettings: ObservableObject {
    static let shared = ScreenSaverSettings()
    
    private let defaults = ScreenSaverDefaults(forModuleWithName: "com.paradisecity.screensaver") ?? UserDefaults.standard
    
    // Published properties for UI binding
    @Published var apiEndpoint: String
    @Published var updateInterval: Double
    @Published var colorTheme: ColorTheme
    @Published var showClock: Bool
    @Published var showBuildings: Bool
    @Published var showAgents: Bool
    @Published var showEvents: Bool
    @Published var showSystemHealth: Bool
    @Published var selectedBuildings: [String]
    @Published var idleTimeout: Double
    @Published var useWebSocket: Bool
    @Published var cacheEnabled: Bool
    
    private var cancellables = Set<AnyCancellable>()
    
    private init() {
        // Initialize with defaults or saved values
        self.apiEndpoint = defaults.string(forKey: "apiEndpoint") ?? "http://localhost:3000/api"
        self.updateInterval = defaults.double(forKey: "updateInterval")
        if self.updateInterval == 0 { self.updateInterval = 5.0 }
        
        let themeString = defaults.string(forKey: "colorTheme") ?? "cyan"
        self.colorTheme = ColorTheme(rawValue: themeString) ?? .cyan
        
        self.showClock = defaults.object(forKey: "showClock") as? Bool ?? true
        self.showBuildings = defaults.object(forKey: "showBuildings") as? Bool ?? true
        self.showAgents = defaults.object(forKey: "showAgents") as? Bool ?? true
        self.showEvents = defaults.object(forKey: "showEvents") as? Bool ?? true
        self.showSystemHealth = defaults.object(forKey: "showSystemHealth") as? Bool ?? true
        
        self.selectedBuildings = defaults.stringArray(forKey: "selectedBuildings") ?? []
        if self.selectedBuildings.isEmpty {
            self.selectedBuildings = BuildingType.allCases.map { $0.rawValue }
        }
        
        self.idleTimeout = defaults.double(forKey: "idleTimeout")
        if self.idleTimeout == 0 { self.idleTimeout = 300 }
        
        self.useWebSocket = defaults.object(forKey: "useWebSocket") as? Bool ?? true
        self.cacheEnabled = defaults.object(forKey: "cacheEnabled") as? Bool ?? true
        
        // Subscribe to changes and save
        setupObservers()
    }
    
    private func setupObservers() {
        Publishers.MergeMany([
            $apiEndpoint.dropFirst().map { _ in () }.eraseToAnyPublisher(),
            $updateInterval.dropFirst().map { _ in () }.eraseToAnyPublisher(),
            $colorTheme.dropFirst().map { _ in () }.eraseToAnyPublisher(),
            $showClock.dropFirst().map { _ in () }.eraseToAnyPublisher(),
            $showBuildings.dropFirst().map { _ in () }.eraseToAnyPublisher(),
            $showAgents.dropFirst().map { _ in () }.eraseToAnyPublisher(),
            $showEvents.dropFirst().map { _ in () }.eraseToAnyPublisher(),
            $showSystemHealth.dropFirst().map { _ in () }.eraseToAnyPublisher(),
            $selectedBuildings.dropFirst().map { _ in () }.eraseToAnyPublisher(),
            $idleTimeout.dropFirst().map { _ in () }.eraseToAnyPublisher(),
            $useWebSocket.dropFirst().map { _ in () }.eraseToAnyPublisher(),
            $cacheEnabled.dropFirst().map { _ in () }.eraseToAnyPublisher()
        ])
        .debounce(for: .milliseconds(500), scheduler: RunLoop.main)
        .sink { [weak self] _ in
            self?.save()
        }
        .store(in: &cancellables)
    }
    
    func save() {
        defaults.set(apiEndpoint, forKey: "apiEndpoint")
        defaults.set(updateInterval, forKey: "updateInterval")
        defaults.set(colorTheme.rawValue, forKey: "colorTheme")
        defaults.set(showClock, forKey: "showClock")
        defaults.set(showBuildings, forKey: "showBuildings")
        defaults.set(showAgents, forKey: "showAgents")
        defaults.set(showEvents, forKey: "showEvents")
        defaults.set(showSystemHealth, forKey: "showSystemHealth")
        defaults.set(selectedBuildings, forKey: "selectedBuildings")
        defaults.set(idleTimeout, forKey: "idleTimeout")
        defaults.set(useWebSocket, forKey: "useWebSocket")
        defaults.set(cacheEnabled, forKey: "cacheEnabled")
        
        defaults.synchronize()
    }
    
    func resetToDefaults() {
        apiEndpoint = "http://localhost:3000/api"
        updateInterval = 5.0
        colorTheme = .cyan
        showClock = true
        showBuildings = true
        showAgents = true
        showEvents = true
        showSystemHealth = true
        selectedBuildings = BuildingType.allCases.map { $0.rawValue }
        idleTimeout = 300
        useWebSocket = true
        cacheEnabled = true
        save()
    }
}
