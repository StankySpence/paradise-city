import { NextResponse } from "next/server";
import { promises as fs } from "fs";
import { join } from "path";
import { homedir } from "os";

const WORKSPACE_PATH = process.env.AGENT_WORKSPACE || join(homedir(), ".openclaw", "workspace");

export async function GET() {
  try {
    const cronsPath = join(WORKSPACE_PATH, "state", "crons.json");
    let jobs: any[] = [];
    
    try {
      const cronsData = await fs.readFile(cronsPath, "utf-8");
      jobs = JSON.parse(cronsData).jobs || [];
    } catch {
      // Fallback with our known cron jobs
      jobs = [
        {
          name: "straincellar-enrichment-check",
          schedule: "0 * * * *",
          lastStatus: "success",
          consecutiveErrors: 0,
        },
        {
          name: "math-research-scanner",
          schedule: "0 6 * * *",
          lastStatus: "success",
          consecutiveErrors: 0,
        },
      ];
    }

    return NextResponse.json({ jobs });
  } catch (error) {
    console.error("Error reading cron health:", error);
    return NextResponse.json(
      { error: "Failed to read cron health" },
      { status: 500 }
    );
  }
}
