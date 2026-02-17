import Foundation

// MARK: - Cache Manager
class CacheManager {
    static let shared = CacheManager()
    
    private let fileManager = FileManager.default
    private var cacheDirectory: URL {
        let urls = fileManager.urls(for: .cachesDirectory, in: .userDomainMask)
        let cacheDir = urls[0].appendingPathComponent("ParadiseCityScreenSaver", isDirectory: true)
        
        if !fileManager.fileExists(atPath: cacheDir.path) {
            try? fileManager.createDirectory(at: cacheDir, withIntermediateDirectories: true)
        }
        
        return cacheDir
    }
    
    private var cacheFile: URL {
        cacheDirectory.appendingPathComponent("city_status.json")
    }
    
    private let cacheValidityDuration: TimeInterval = 3600 // 1 hour
    
    func saveCityStatus(_ status: CityStatus) {
        do {
            let encoder = JSONEncoder()
            encoder.dateEncodingStrategy = .iso8601
            
            // Create a cache wrapper with timestamp
            let wrapper = CacheWrapper(
                cityStatus: status,
                cachedAt: Date()
            )
            
            let data = try encoder.encode(wrapper)
            try data.write(to: cacheFile)
        } catch {
            print("Failed to save cache: \(error)")
        }
    }
    
    func loadCityStatus() -> CityStatus? {
        guard fileManager.fileExists(atPath: cacheFile.path) else {
            return nil
        }
        
        do {
            let data = try Data(contentsOf: cacheFile)
            let decoder = JSONDecoder()
            decoder.dateDecodingStrategy = .iso8601
            
            let wrapper = try decoder.decode(CacheWrapper.self, from: data)
            
            // Check if cache is still valid
            let age = Date().timeIntervalSince(wrapper.cachedAt)
            if age > cacheValidityDuration {
                return nil // Cache expired
            }
            
            return wrapper.cityStatus
        } catch {
            print("Failed to load cache: \(error)")
            return nil
        }
    }
    
    func clearCache() {
        try? fileManager.removeItem(at: cacheFile)
    }
}

// MARK: - Cache Wrapper
struct CacheWrapper: Codable {
    let cityStatus: CityStatus
    let cachedAt: Date
}

// MARK: - CityStatus Codable Extension
extension CityStatus: Codable {
    enum CodingKeys: String, CodingKey {
        case buildings, agents, events, health, lastUpdate, isConnected
    }
    
    init(from decoder: Decoder) throws {
        let container = try decoder.container(keyedBy: CodingKeys.self)
        buildings = try container.decode([Building].self, forKey: .buildings)
        agents = try container.decode([AgentActivity].self, forKey: .agents)
        events = try container.decode([ParadiseEvent].self, forKey: .events)
        health = try container.decodeIfPresent(SystemHealth.self, forKey: .health)
        lastUpdate = try container.decode(Date.self, forKey: .lastUpdate)
        isConnected = try container.decode(Bool.self, forKey: .isConnected)
    }
    
    func encode(to encoder: Encoder) throws {
        var container = encoder.container(keyedBy: CodingKeys.self)
        try container.encode(buildings, forKey: .buildings)
        try container.encode(agents, forKey: .agents)
        try container.encode(events, forKey: .events)
        try container.encode(health, forKey: .health)
        try container.encode(lastUpdate, forKey: .lastUpdate)
        try container.encode(isConnected, forKey: .isConnected)
    }
}
