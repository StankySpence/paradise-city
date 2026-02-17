import { v } from "convex/values";
import { query, mutation } from "./_generated/server";

// Activities
export const getActivities = query({
  handler: async (ctx) => {
    return await ctx.db
      .query("activities")
      .order("desc")
      .take(50);
  },
});

export const addActivity = mutation({
  args: {
    type: v.string(),
    description: v.string(),
    agentId: v.optional(v.string()),
    metadata: v.optional(v.object({})),
  },
  handler: async (ctx, args) => {
    return await ctx.db.insert("activities", {
      ...args,
      timestamp: Date.now(),
    });
  },
});

// Calendar Events
export const getCalendarEvents = query({
  handler: async (ctx) => {
    return await ctx.db
      .query("calendarEvents")
      .withIndex("by_startTime")
      .order("asc")
      .take(100);
  },
});

export const addCalendarEvent = mutation({
  args: {
    title: v.string(),
    description: v.optional(v.string()),
    startTime: v.number(),
    endTime: v.number(),
    type: v.string(),
    color: v.optional(v.string()),
    allDay: v.optional(v.boolean()),
  },
  handler: async (ctx, args) => {
    return await ctx.db.insert("calendarEvents", args);
  },
});

// Tasks
export const getTasks = query({
  args: {
    status: v.optional(v.string()),
    category: v.optional(v.string()),
  },
  handler: async (ctx, args) => {
    let query = ctx.db.query("tasks");
    
    if (args.status) {
      query = query.withIndex("by_status", (q) => q.eq("status", args.status));
    }
    
    return await query.order("desc").take(100);
  },
});

export const addTask = mutation({
  args: {
    title: v.string(),
    description: v.optional(v.string()),
    category: v.string(),
    priority: v.string(),
    effort: v.string(),
    reasoning: v.optional(v.string()),
    nextAction: v.optional(v.string()),
  },
  handler: async (ctx, args) => {
    const now = Date.now();
    return await ctx.db.insert("tasks", {
      ...args,
      status: "suggested",
      createdAt: now,
      updatedAt: now,
    });
  },
});

export const approveTask = mutation({
  args: { id: v.id("tasks") },
  handler: async (ctx, args) => {
    await ctx.db.patch(args.id, { 
      status: "approved", 
      approved: true,
      updatedAt: Date.now(),
    });
  },
});

export const rejectTask = mutation({
  args: { id: v.id("tasks") },
  handler: async (ctx, args) => {
    await ctx.db.patch(args.id, { 
      status: "rejected",
      updatedAt: Date.now(),
    });
  },
});

// Contacts
export const getContacts = query({
  args: { status: v.optional(v.string()) },
  handler: async (ctx, args) => {
    let query = ctx.db.query("contacts");
    
    if (args.status) {
      query = query.withIndex("by_status", (q) => q.eq("status", args.status));
    }
    
    return await query.take(100);
  },
});

// Content Drafts
export const getContentDrafts = query({
  args: { status: v.optional(v.string()) },
  handler: async (ctx, args) => {
    let query = ctx.db.query("contentDrafts");
    
    if (args.status) {
      query = query.withIndex("by_status", (q) => q.eq("status", args.status));
    }
    
    return await query.order("desc").take(100);
  },
});

export const addContentDraft = mutation({
  args: {
    title: v.string(),
    content: v.string(),
    platform: v.string(),
  },
  handler: async (ctx, args) => {
    const now = Date.now();
    return await ctx.db.insert("contentDrafts", {
      ...args,
      status: "draft",
      createdAt: now,
      updatedAt: now,
    });
  },
});

export const updateContentStatus = mutation({
  args: {
    id: v.id("contentDrafts"),
    status: v.string(),
  },
  handler: async (ctx, args) => {
    const updates: any = { 
      status: args.status,
      updatedAt: Date.now(),
    };
    
    if (args.status === "published") {
      updates.publishedAt = Date.now();
    }
    
    await ctx.db.patch(args.id, updates);
  },
});

// Ecosystem Products
export const getEcosystemProducts = query({
  handler: async (ctx) => {
    return await ctx.db
      .query("ecosystemProducts")
      .order("desc")
      .take(50);
  },
});

export const getEcosystemProductBySlug = query({
  args: { slug: v.string() },
  handler: async (ctx, args) => {
    return await ctx.db
      .query("ecosystemProducts")
      .withIndex("by_slug", (q) => q.eq("slug", args.slug))
      .first();
  },
});
