import { defineSchema, defineTable } from "convex/server";
import { v } from "convex/values";

export default defineSchema({
  activities: defineTable({
    type: v.string(),
    description: v.string(),
    timestamp: v.number(),
    agentId: v.optional(v.string()),
    metadata: v.optional(v.object({})),
  })
    .index("by_timestamp", ["timestamp"])
    .index("by_agent", ["agentId"]),

  calendarEvents: defineTable({
    title: v.string(),
    description: v.optional(v.string()),
    startTime: v.number(),
    endTime: v.number(),
    type: v.string(),
    color: v.optional(v.string()),
    allDay: v.optional(v.boolean()),
  })
    .index("by_startTime", ["startTime"]),

  tasks: defineTable({
    title: v.string(),
    description: v.optional(v.string()),
    category: v.string(),
    priority: v.string(),
    effort: v.string(),
    status: v.string(),
    reasoning: v.optional(v.string()),
    nextAction: v.optional(v.string()),
    approved: v.optional(v.boolean()),
    createdAt: v.number(),
    updatedAt: v.number(),
  })
    .index("by_status", ["status"])
    .index("by_category", ["category"])
    .index("by_createdAt", ["createdAt"]),

  contacts: defineTable({
    name: v.string(),
    email: v.optional(v.string()),
    phone: v.optional(v.string()),
    company: v.optional(v.string()),
    status: v.string(),
    lastInteraction: v.optional(v.number()),
    nextAction: v.optional(v.string()),
    notes: v.optional(v.string()),
  })
    .index("by_status", ["status"]),

  contentDrafts: defineTable({
    title: v.string(),
    content: v.string(),
    platform: v.string(),
    status: v.string(),
    createdAt: v.number(),
    updatedAt: v.number(),
    publishedAt: v.optional(v.number()),
  })
    .index("by_status", ["status"])
    .index("by_createdAt", ["createdAt"]),

  ecosystemProducts: defineTable({
    slug: v.string(),
    name: v.string(),
    description: v.string(),
    status: v.string(),
    health: v.number(),
    metrics: v.optional(v.object({
      users: v.optional(v.number()),
      revenue: v.optional(v.number()),
      growth: v.optional(v.number()),
    })),
    updatedAt: v.number(),
  })
    .index("by_slug", ["slug"])
    .index("by_status", ["status"]),
});
