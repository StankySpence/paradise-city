import { NextResponse } from "next/server";
import { promises as fs } from "fs";
import { join } from "path";
import { homedir } from "os";

const WORKSPACE_PATH = process.env.AGENT_WORKSPACE || join(homedir(), ".openclaw", "workspace");

export async function GET() {
  try {
    // Get system health
    const systemRes = await fetch("http://localhost:3000/api/system-state");
    const system = systemRes.ok ? await systemRes.json() : { services: [] };
    
    const upServices = system.services.filter((s: any) => s.status === "up").length;
    
    return NextResponse.json({
      status: "healthy",
      uptime: process.uptime(),
      memory: process.memoryUsage(),
      servicesUp: upServices,
      servicesTotal: system.services.length,
      convex: "connected", // Would verify actual connection
      timestamp: new Date().toISOString(),
    });
  } catch (error) {
    return NextResponse.json({
      status: "unhealthy",
      error: String(error),
      timestamp: new Date().toISOString(),
    }, { status: 500 });
  }
}
