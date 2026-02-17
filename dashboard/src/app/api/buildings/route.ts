import { NextResponse } from "next/server";

const FLASK_BACKEND_URL = process.env.FLASK_BACKEND_URL || "http://localhost:5000";
const REQUEST_TIMEOUT = 5000; // 5 seconds

/**
 * GET /api/buildings
 * 
 * Fetches real building status from Paradise City Flask backend.
 * Falls back to cached data or error state if backend is unavailable.
 */
export async function GET() {
  try {
    // Create an AbortController for timeout
    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), REQUEST_TIMEOUT);

    // Fetch from Flask backend
    const response = await fetch(`${FLASK_BACKEND_URL}/api/buildings`, {
      signal: controller.signal,
      headers: {
        "Accept": "application/json",
      },
    });

    clearTimeout(timeoutId);

    if (!response.ok) {
      console.error(`Flask backend returned ${response.status}: ${response.statusText}`);
      return NextResponse.json(
        { 
          error: "Backend unavailable", 
          message: `Paradise City backend returned ${response.status}`,
          buildings: getOfflineBuildings()
        },
        { status: 503 }
      );
    }

    const data = await response.json();
    
    // Transform the data to match our frontend expectations
    const transformedBuildings = transformBuildings(data);
    
    return NextResponse.json({ 
      buildings: transformedBuildings,
      source: "paradise-city",
      timestamp: new Date().toISOString()
    });

  } catch (error) {
    console.error("Error fetching buildings from Paradise City:", error);
    
    // Check if it's a timeout/abort error
    if (error instanceof Error && error.name === "AbortError") {
      return NextResponse.json(
        { 
          error: "Request timeout",
          message: "Paradise City backend is not responding (timeout)",
          buildings: getOfflineBuildings()
        },
        { status: 504 }
      );
    }

    // Return offline state with error
    return NextResponse.json(
      { 
        error: "Connection failed",
        message: "Could not connect to Paradise City backend. Is it running on port 5000?",
        buildings: getOfflineBuildings()
      },
      { status: 503 }
    );
  }
}

/**
 * Transform building data from Flask backend format to dashboard format
 */
function transformBuildings(data: Record<string, any>): Record<string, any> {
  const transformed: Record<string, any> = {};
  
  for (const [id, building] of Object.entries(data)) {
    transformed[id] = {
      id: building.id || id,
      name: building.name || id,
      icon: building.icon || "🏢",
      status: mapStatus(building.status),
      health: building.health ?? 50,
      metrics: building.metrics || {},
      description: building.description || "",
      recentActivity: building.recent_activity || [],
    };
  }
  
  return transformed;
}

/**
 * Map Flask status values to dashboard status values
 */
function mapStatus(status: string): string {
  const statusMap: Record<string, string> = {
    "online": "online",
    "idle": "online",
    "active": "online",
    "warning": "warning",
    "paused": "warning",
    "offline": "offline",
    "error": "offline",
    "critical": "offline",
  };
  
  return statusMap[status?.toLowerCase()] || "unknown";
}

/**
 * Get offline building data when backend is unavailable
 */
function getOfflineBuildings(): Record<string, any> {
  const buildings = [
    { id: "factory", name: "Factory", icon: "🏭" },
    { id: "library", name: "Library", icon: "📚" },
    { id: "museum", name: "Museum", icon: "🗺️" },
    { id: "test_track", name: "Test Track", icon: "🧪" },
    { id: "repair_shop", name: "Repair Shop", icon: "🔧" },
    { id: "immigration", name: "Immigration", icon: "🐝" },
    { id: "control_tower", name: "Control Tower", icon: "🗼" },
    { id: "memory", name: "Memory", icon: "💾" },
    { id: "notifications", name: "Notifications", icon: "📡" },
  ];
  
  const offline: Record<string, any> = {};
  for (const b of buildings) {
    offline[b.id] = {
      ...b,
      status: "offline",
      health: 0,
      metrics: {},
      description: "Backend unavailable",
      recentActivity: [],
    };
  }
  
  return offline;
}
