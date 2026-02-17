import { NextResponse } from "next/server";

const FLASK_BACKEND_URL = process.env.FLASK_BACKEND_URL || "http://localhost:5000";
const REQUEST_TIMEOUT = 5000;

/**
 * GET /api/status
 * 
 * Fetches overall system status from Paradise City Flask backend.
 */
export async function GET() {
  try {
    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), REQUEST_TIMEOUT);

    const response = await fetch(`${FLASK_BACKEND_URL}/api/status`, {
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
          status: "unknown",
          message: `Paradise City backend returned ${response.status}`
        },
        { status: 503 }
      );
    }

    const data = await response.json();
    
    return NextResponse.json({ 
      ...data,
      source: "paradise-city",
      timestamp: new Date().toISOString()
    });

  } catch (error) {
    console.error("Error fetching status from Paradise City:", error);
    
    return NextResponse.json(
      { 
        error: "Connection failed",
        status: "unknown",
        message: "Could not connect to Paradise City backend"
      },
      { status: 503 }
    );
  }
}
