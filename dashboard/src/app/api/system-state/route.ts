import { NextResponse } from "next/server";
import { promises as fs } from "fs";
import { join } from "path";
import { homedir } from "os";

const WORKSPACE_PATH = process.env.AGENT_WORKSPACE || join(homedir(), ".openclaw", "workspace");

export async function GET() {
  try {
    // Read servers.json
    const serversPath = join(WORKSPACE_PATH, "state", "servers.json");
    let services: any[] = [];
    
    try {
      const serversData = await fs.readFile(serversPath, "utf-8");
      const servers = JSON.parse(serversData);
      services = Object.entries(servers).map(([name, info]: [string, any]) => ({
        name,
        status: info.status || "unknown",
        port: info.port || 0,
        lastCheck: info.lastCheck || new Date().toISOString(),
      }));
    } catch {
      // Fallback data if file doesn't exist
      services = [
        { name: "Dashboard", status: "up", port: 5000, lastCheck: new Date().toISOString() },
        { name: "Agent Runtime", status: "up", port: 3000, lastCheck: new Date().toISOString() },
        { name: "Cron Scheduler", status: "up", port: 0, lastCheck: new Date().toISOString() },
        { name: "File Watcher", status: "up", port: 0, lastCheck: new Date().toISOString() },
      ];
    }

    // Read branch check
    const branchPath = join(WORKSPACE_PATH, "state", "branch-check.json");
    let branches: any[] = [];
    
    try {
      const branchData = await fs.readFile(branchPath, "utf-8");
      branches = JSON.parse(branchData).branches || [];
    } catch {
      branches = [];
    }

    return NextResponse.json({
      services,
      branches,
      timestamp: new Date().toISOString(),
    });
  } catch (error) {
    console.error("Error reading system state:", error);
    return NextResponse.json(
      { error: "Failed to read system state" },
      { status: 500 }
    );
  }
}
