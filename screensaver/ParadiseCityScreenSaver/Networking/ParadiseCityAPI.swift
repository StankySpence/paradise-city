import Foundation
import Combine

// MARK: - API Client
class ParadiseCityAPI: ObservableObject {
    static let shared = ParadiseCityAPI()
    
    @Published var cityStatus = CityStatus()
    @Published var isLoading = false
    @Published var lastError: Error?
    
    private var cancellables = Set<AnyCancellable>()
    private var updateTimer: Timer?
    private var webSocketTask: URLSessionWebSocketTask?
    private let cacheManager = CacheManager.shared
    
    private var baseURL: String {
        ScreenSaverSettings.shared.apiEndpoint
    }
    
    private var updateInterval: TimeInterval {
        ScreenSaverSettings.shared.updateInterval
    }
    
    func startUpdates() {
        stopUpdates()
        
        // Load cached data first
        if let cached = cacheManager.loadCityStatus() {
            cityStatus = cached
        }
        
        // Initial fetch
        fetchAllData()
        
        // Setup periodic updates
        updateTimer = Timer.scheduledTimer(withTimeInterval: updateInterval, repeats: true) { [weak self] _ in
            self?.fetchAllData()
        }
        
        // Setup WebSocket if enabled
        if ScreenSaverSettings.shared.useWebSocket {
            connectWebSocket()
        }
    }
    
    func stopUpdates() {
        updateTimer?.invalidate()
        updateTimer = nil
        disconnectWebSocket()
    }
    
    // MARK: - REST API Calls
    private func fetchAllData() {
        isLoading = true
        
        let group = DispatchGroup()
        var newStatus = CityStatus()
        
        // Fetch buildings
        group.enter()
        fetchBuildings { buildings in
            newStatus.buildings = buildings
            group.leave()
        }
        
        // Fetch agents
        group.enter()
        fetchAgents { agents in
            newStatus.agents = agents
            group.leave()
        }
        
        // Fetch events
        group.enter()
        fetchEvents { events in
            newStatus.events = events
            group.leave()
        }
        
        // Fetch health
        group.enter()
        fetchHealth { health in
            newStatus.health = health
            group.leave()
        }
        
        group.notify(queue: .main) { [weak self] in
            guard let self = self else { return }
            newStatus.lastUpdate = Date()
            newStatus.isConnected = true
            self.cityStatus = newStatus
            self.isLoading = false
            self.lastError = nil
            
            // Cache the data
            if ScreenSaverSettings.shared.cacheEnabled {
                self.cacheManager.saveCityStatus(newStatus)
            }
        }
    }
    
    private func fetchBuildings(completion: @escaping ([Building]) -> Void) {
        guard let url = URL(string: "\(baseURL)/buildings") else {
            completion([])
            return
        }
        
        URLSession.shared.dataTask(with: url) { data, response, error in
            DispatchQueue.main.async {
                if let error = error {
                    self.lastError = error
                    completion(self.cityStatus.buildings) // Return cached on error
                    return
                }
                
                guard let data = data else {
                    completion([])
                    return
                }
                
                do {
                    let decoder = JSONDecoder()
                    decoder.dateDecodingStrategy = .iso8601
                    let response = try decoder.decode(BuildingsResponse.self, from: data)
                    completion(response.buildings)
                } catch {
                    self.lastError = error
                    completion(self.cityStatus.buildings)
                }
            }
        }.resume()
    }
    
    private func fetchAgents(completion: @escaping ([AgentActivity]) -> Void) {
        guard let url = URL(string: "\(baseURL)/agents") else {
            completion([])
            return
        }
        
        URLSession.shared.dataTask(with: url) { data, response, error in
            DispatchQueue.main.async {
                if let error = error {
                    self.lastError = error
                    completion(self.cityStatus.agents)
                    return
                }
                
                guard let data = data else {
                    completion([])
                    return
                }
                
                do {
                    let decoder = JSONDecoder()
                    decoder.dateDecodingStrategy = .iso8601
                    let response = try decoder.decode(AgentsResponse.self, from: data)
                    completion(response.agents)
                } catch {
                    self.lastError = error
                    completion(self.cityStatus.agents)
                }
            }
        }.resume()
    }
    
    private func fetchEvents(completion: @escaping ([ParadiseEvent]) -> Void) {
        guard let url = URL(string: "\(baseURL)/events") else {
            completion([])
            return
        }
        
        URLSession.shared.dataTask(with: url) { data, response, error in
            DispatchQueue.main.async {
                if let error = error {
                    self.lastError = error
                    completion(self.cityStatus.events)
                    return
                }
                
                guard let data = data else {
                    completion([])
                    return
                }
                
                do {
                    let decoder = JSONDecoder()
                    decoder.dateDecodingStrategy = .iso8601
                    let response = try decoder.decode(EventsResponse.self, from: data)
                    completion(response.events)
                } catch {
                    self.lastError = error
                    completion(self.cityStatus.events)
                }
            }
        }.resume()
    }
    
    private func fetchHealth(completion: @escaping (SystemHealth?) -> Void) {
        guard let url = URL(string: "\(baseURL)/health") else {
            completion(nil)
            return
        }
        
        URLSession.shared.dataTask(with: url) { data, response, error in
            DispatchQueue.main.async {
                if let error = error {
                    self.lastError = error
                    completion(self.cityStatus.health)
                    return
                }
                
                guard let data = data else {
                    completion(nil)
                    return
                }
                
                do {
                    let decoder = JSONDecoder()
                    decoder.dateDecodingStrategy = .iso8601
                    let response = try decoder.decode(HealthResponse.self, from: data)
                    completion(response.health)
                } catch {
                    self.lastError = error
                    completion(self.cityStatus.health)
                }
            }
        }.resume()
    }
    
    // MARK: - WebSocket
    private func connectWebSocket() {
        guard let url = URL(string: "\(baseURL)/ws") else { return }
        
        var request = URLRequest(url: url)
        request.timeoutInterval = 5
        
        webSocketTask = URLSession.shared.webSocketTask(with: request)
        webSocketTask?.delegate = self
        webSocketTask?.resume()
        
        receiveWebSocketMessage()
    }
    
    private func disconnectWebSocket() {
        webSocketTask?.cancel(with: .normalClosure, reason: nil)
        webSocketTask = nil
    }
    
    private func receiveWebSocketMessage() {
        webSocketTask?.receive { [weak self] result in
            guard let self = self else { return }
            
            switch result {
            case .success(let message):
                switch message {
                case .string(let text):
                    self.handleWebSocketMessage(text)
                case .data(let data):
                    if let text = String(data: data, encoding: .utf8) {
                        self.handleWebSocketMessage(text)
                    }
                @unknown default:
                    break
                }
                self.receiveWebSocketMessage()
                
            case .failure(let error):
                print("WebSocket error: \(error)")
                DispatchQueue.main.asyncAfter(deadline: .now() + 5) {
                    self.connectWebSocket()
                }
            }
        }
    }
    
    private func handleWebSocketMessage(_ text: String) {
        guard let data = text.data(using: .utf8) else { return }
        
        do {
            let decoder = JSONDecoder()
            decoder.dateDecodingStrategy = .iso8601
            
            if let update = try? decoder.decode(BuildingsResponse.self, from: data) {
                DispatchQueue.main.async {
                    self.cityStatus.buildings = update.buildings
                    self.cityStatus.lastUpdate = Date()
                }
            } else if let update = try? decoder.decode(AgentsResponse.self, from: data) {
                DispatchQueue.main.async {
                    self.cityStatus.agents = update.agents
                    self.cityStatus.lastUpdate = Date()
                }
            } else if let update = try? decoder.decode(EventsResponse.self, from: data) {
                DispatchQueue.main.async {
                    self.cityStatus.events = update.events
                    self.cityStatus.lastUpdate = Date()
                }
            }
        }
    }
}

// MARK: - WebSocket Delegate
extension ParadiseCityAPI: URLSessionWebSocketDelegate {
    func urlSession(_ session: URLSession, webSocketTask: URLSessionWebSocketTask, didOpenWithProtocol protocol: String?) {
        print("WebSocket connected")
    }
    
    func urlSession(_ session: URLSession, webSocketTask: URLSessionWebSocketTask, didCloseWith closeCode: URLSessionWebSocketTask.CloseCode, reason: Data?) {
        print("WebSocket disconnected")
        DispatchQueue.main.asyncAfter(deadline: .now() + 5) { [weak self] in
            self?.connectWebSocket()
        }
    }
}
