import { NextResponse } from "next/server";

const FLASK_BACKEND_URL = process.env.FLASK_BACKEND_URL || "http://localhost:5000";
const REQUEST_TIMEOUT = 5000;

/**
 * GET /api/events
 * 
 * Fetches recent events from Paradise City Flask backend.
 */
export async function GET(request: Request) {
  try {
    const { searchParams } = new URL(request.url);
    const limit = searchParams.get("limit") || "50";
    
    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), REQUEST_TIMEOUT);

    const response = await fetch(`${FLASK_BACKEND_URL}/api/events?limit=${limit}`, {
      signal: controller.signal,
      headers: {
        "Accept": "application/json",
      },
    });

    clearTimeout(timeoutId);

    if (!response.ok) {
      return NextResponse.json(
        { 
          error: "Backend unavailable",
          events: [],
          message: `Paradise City backend returned ${response.status}`
        },
        { status: 503 }
      );
    }

    const events = await response.json();
    
    return NextResponse.json({ 
      events: Array.isArray(events) ? events : [],
      source: "paradise-city",
      timestamp: new Date().toISOString()
    });

  } catch (error) {
    console.error("Error fetching events from Paradise City:", error);
    
    return NextResponse.json(
      { 
        error: "Connection failed",
        message: "Could not connect to Paradise City backend",
        events: []
      },
      { status: 503 }
    );
  }
}
