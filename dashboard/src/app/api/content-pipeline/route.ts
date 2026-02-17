import { NextResponse } from "next/server";
import { promises as fs } from "fs";
import { join } from "path";
import { homedir } from "os";

const WORKSPACE_PATH = process.env.AGENT_WORKSPACE || join(homedir(), ".openclaw", "workspace");

export async function GET() {
  try {
    const pipelinePath = join(WORKSPACE_PATH, "content", "queue.md");
    let content = "";
    
    try {
      content = await fs.readFile(pipelinePath, "utf-8");
    } catch {
      content = "";
    }

    // Parse markdown for status markers
    const draft = (content.match(/- \[ \]/g) || []).length;
    const review = (content.match(/- \[\?\]/g) || []).length;
    const approved = (content.match(/- \[x\]/g) || []).length;
    const published = (content.match(/- \[p\]/g) || []).length;

    return NextResponse.json({
      draft,
      review,
      approved,
      published,
      total: draft + review + approved + published,
    });
  } catch (error) {
    console.error("Error reading content pipeline:", error);
    return NextResponse.json(
      { error: "Failed to read content pipeline" },
      { status: 500 }
    );
  }
}
