import Foundation
import Combine

// MARK: - Paradise City View Model
class ParadiseCityViewModel: ObservableObject {
    @Published var cityStatus = CityStatus()
    @Published var isLoading = false
    @Published var currentTime = Date()
    @Published var errorMessage: String?
    
    private let api = ParadiseCityAPI.shared
    private let settings = ScreenSaverSettings.shared
    private var cancellables = Set<AnyCancellable>()
    private var clockTimer: Timer?
    
    init() {
        setupBindings()
    }
    
    private func setupBindings() {
        // Bind API state to view model
        api.$cityStatus
            .receive(on: RunLoop.main)
            .assign(to: &$cityStatus)
        
        api.$isLoading
            .receive(on: RunLoop.main)
            .assign(to: &$isLoading)
        
        api.$lastError
            .receive(on: RunLoop.main)
            .map { error -> String? in
                guard let error = error else { return nil }
                return error.localizedDescription
            }
            .assign(to: &$errorMessage)
        
        // Start clock
        startClock()
    }
    
    func startUpdates() {
        api.startUpdates()
        startClock()
    }
    
    func stopUpdates() {
        api.stopUpdates()
        stopClock()
    }
    
    private func startClock() {
        stopClock()
        currentTime = Date()
        clockTimer = Timer.scheduledTimer(withTimeInterval: 1.0, repeats: true) { [weak self] _ in
            self?.currentTime = Date()
        }
    }
    
    private func stopClock() {
        clockTimer?.invalidate()
        clockTimer = nil
    }
    
    // MARK: - Computed Properties
    var filteredBuildings: [Building] {
        let selected = Set(settings.selectedBuildings)
        return cityStatus.buildings.filter { building in
            selected.contains(building.type.rawValue)
        }
    }
    
    var activeAgents: [AgentActivity] {
        cityStatus.agents.filter { $0.status != .offline }
    }
    
    var recentEvents: [ParadiseEvent] {
        Array(cityStatus.events.prefix(10))
    }
    
    var systemHealth: SystemHealth? {
        cityStatus.health
    }
    
    var isConnected: Bool {
        cityStatus.isConnected
    }
    
    var lastUpdateText: String {
        let formatter = RelativeDateTimeFormatter()
        formatter.unitsStyle = .short
        return formatter.localizedString(for: cityStatus.lastUpdate, relativeTo: Date())
    }
    
    var connectionStatusColor: String {
        isConnected ? "statusOnline" : "statusOffline"
    }
    
    // MARK: - Actions
    func refresh() {
        api.startUpdates()
    }
    
    func toggleBuilding(_ buildingType: String) {
        var selected = settings.selectedBuildings
        if selected.contains(buildingType) {
            selected.removeAll { $0 == buildingType }
        } else {
            selected.append(buildingType)
        }
        settings.selectedBuildings = selected
    }
}
