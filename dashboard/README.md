# OpenClaw Mission Control

Next.js 15 + Convex + Tailwind CSS v4 dashboard for monitoring autonomous AI agents.

## Stack

- **Next.js 15** (App Router)
- **Convex** (Real-time backend)
- **Tailwind CSS v4**
- **Framer Motion**
- **ShadCN UI**
- **Lucide Icons**
- **TypeScript**

## Features

- **Home**: System health, agent status, cron health, revenue, content pipeline
- **Ops**: Operations, Tasks, Calendar
- **Agents**: Agent registry, Models
- **Chat**: Chat interface, Command center
- **Content**: Content pipeline management
- **Comms**: Communications hub, CRM
- **Knowledge**: Knowledge base, Ecosystem
- **Code**: Code pipeline, Repositories

## Quick Start

```bash
# Install dependencies
npm install

# Set up Convex
npx convex dev

# Run development server
npm run dev

# Open http://localhost:3000
```

## Environment Variables

```bash
NEXT_PUBLIC_CONVEX_URL=your_convex_url
AGENT_WORKSPACE=~/.openclaw/workspace
```

## Design System

- **Dark mode only** (#0a0a0f background)
- **Glass cards**: `bg-white/[0.03] backdrop-blur-xl border-white/[0.06]`
- **Border radius**: 16-20px
- **Accent colors**: Cyan (#00d4ff), Green (#00ff88), Purple (#a855f7)
- **Typography**: Inter (body), JetBrains Mono (monospace)

## Architecture

The dashboard reads from two sources:
1. **Convex**: Real-time database for structured data
2. **Local API routes**: Filesystem at `~/.openclaw/workspace/`

## API Routes

- `/api/system-state` - Service health
- `/api/agents` - Agent registry
- `/api/cron-health` - Scheduled jobs
- `/api/revenue` - Financial data
- `/api/content-pipeline` - Content queue
- `/api/health` - System health check

## File Structure

```
src/
  app/
    api/         # API routes
    agents/      # Agents page
    chat/        # Chat page
    code/        # Code page
    comms/       # Comms page
    content/     # Content page
    ecosystem/   # Ecosystem page
    knowledge/   # Knowledge page
    ops/         # Operations page
    layout.tsx   # Root layout
    page.tsx     # Home dashboard
    providers.tsx # Convex provider
  components/
    nav.tsx      # Top navigation
  lib/
    utils.ts     # Utilities
convex/
  schema.ts    # Database schema
  functions.ts # Convex functions
```
