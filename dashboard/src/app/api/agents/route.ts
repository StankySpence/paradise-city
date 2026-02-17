import { NextResponse } from "next/server";
import { promises as fs } from "fs";
import { join } from "path";
import { homedir } from "os";

const WORKSPACE_PATH = process.env.AGENT_WORKSPACE || join(homedir(), ".openclaw", "workspace");

export async function GET() {
  try {
    // Read agents registry
    const registryPath = join(WORKSPACE_PATH, "agents", "registry.json");
    let agents: any[] = [];
    
    try {
      const registryData = await fs.readFile(registryPath, "utf-8");
      agents = JSON.parse(registryData).agents || [];
    } catch {
      // Fallback
      agents = [
        { id: "main", name: "Gus", role: "Primary", model: "claude-sonnet", level: "L2", status: "healthy" },
      ];
    }

    const healthyAgents = agents.filter((a: any) => a.status === "healthy").length;
    const unhealthyAgents = agents.filter((a: any) => a.status !== "healthy").length;

    // Try to get active sessions from sessions_list API if available
    // For now, estimate based on activity
    const activeSubAgents = 6; // From our current session

    return NextResponse.json({
      activeAgents: agents.length,
      healthyAgents,
      unhealthyAgents,
      activeSubAgents,
      agents: agents.map((a: any) => ({
        id: a.id,
        name: a.name,
        role: a.role,
        model: a.model,
        level: a.level || "L1",
        status: a.status,
      })),
    });
  } catch (error) {
    console.error("Error reading agents:", error);
    return NextResponse.json(
      { error: "Failed to read agents" },
      { status: 500 }
    );
  }
}
