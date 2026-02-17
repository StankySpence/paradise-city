import { internal } from "./_generated/api";
import { internalMutation } from "./_generated/server";

export const seed = internalMutation({
  handler: async (ctx) => {
    // Seed activities
    await ctx.db.insert("activities", {
      type: "system",
      description: "Mission Control dashboard initialized",
      timestamp: Date.now(),
    });

    await ctx.db.insert("activities", {
      type: "agent",
      description: "Agent connected successfully",
      agentId: "main",
      timestamp: Date.now() - 60000,
    });

    // Seed calendar events
    await ctx.db.insert("calendarEvents", {
      title: "Dashboard Review",
      startTime: Date.now() + 3600000,
      endTime: Date.now() + 7200000,
      type: "review",
      color: "#00d4ff",
    });

    // Seed tasks
    await ctx.db.insert("tasks", {
      title: "Review agent performance",
      category: "Operations",
      priority: "high",
      effort: "medium",
      status: "suggested",
      reasoning: "Weekly review of agent metrics and trust levels",
      nextAction: "Run performance report",
      createdAt: Date.now(),
      updatedAt: Date.now(),
    });

    // Seed contacts
    await ctx.db.insert("contacts", {
      name: "Example Client",
      email: "client@example.com",
      company: "Example Corp",
      status: "active",
      lastInteraction: Date.now() - 86400000,
    });

    // Seed content drafts
    await ctx.db.insert("contentDrafts", {
      title: "Agent Architecture Overview",
      content: "Draft content about the agent system...",
      platform: "blog",
      status: "draft",
      createdAt: Date.now(),
      updatedAt: Date.now(),
    });

    // Seed ecosystem products
    await ctx.db.insert("ecosystemProducts", {
      slug: "paradise-city",
      name: "Paradise City",
      description: "Multi-agent orchestration framework",
      status: "active",
      health: 98,
      metrics: { users: 1, revenue: 0, growth: 0 },
      updatedAt: Date.now(),
    });

    console.log("Seed data inserted successfully");
  },
});
