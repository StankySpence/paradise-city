import { NextResponse } from "next/server";
import { promises as fs } from "fs";
import { join } from "path";
import { homedir } from "os";

const WORKSPACE_PATH = process.env.AGENT_WORKSPACE || join(homedir(), ".openclaw", "workspace");

export async function GET() {
  try {
    const revenuePath = join(WORKSPACE_PATH, "state", "revenue.json");
    let data: any = {};
    
    try {
      const revenueData = await fs.readFile(revenuePath, "utf-8");
      data = JSON.parse(revenueData);
    } catch {
      // Fallback
      data = {
        current: 125000,
        monthlyBurn: 8500,
        net: 116500,
      };
    }

    return NextResponse.json(data);
  } catch (error) {
    console.error("Error reading revenue:", error);
    return NextResponse.json(
      { error: "Failed to read revenue" },
      { status: 500 }
    );
  }
}
