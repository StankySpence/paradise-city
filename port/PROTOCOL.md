# Port District Protocol

**Building:** Port District
**Purpose:** Multi-Agent Bridges & External Connections
**Status:** Draft

---

## The Metaphor

The Port District is where Paradise City connects to the outside world. Embassies for different AI providers (Antigrav/Gemini, Kiro, Ollama) and MCP server connections live here.

## Embassies

### Antigrav Embassy (Gemini)
Connects to Google's Gemini models via Antigrav.

```json
{
  "name": "Antigrav",
  "provider": "gemini",
  "models": ["gemini-2.0-flash", "gemini-2.0-pro"],
  "capabilities": ["speed", "multimodal", "parallel"]
}
```

### Kiro Embassy (Orchestrator)
Connects to Kiro for orchestration and coordination.

```json
{
  "name": "Kiro",
  "type": "orchestrator",
  "capabilities": ["task_routing", "swarm_management", "coordination"]
}
```

### Ollama Embassy (Local AI)
Connects to local Ollama models for privacy and cost optimization.

```json
{
  "name": "Ollama",
  "provider": "local",
  "models": {
    "reasoning": "nemotron-3-nano",
    "quick": "llama3.2:3b",
    "code": "codellama:7b"
  }
}
```

## Directory Structure (Runtime)

```
~/.autonomous/paradise-city/port/
├── embassies/
│   ├── antigrav/
│   │   ├── config.json
│   │   └── adapter.py
│   ├── kiro/
│   │   ├── config.json
│   │   └── adapter.py
│   └── ollama/
│       ├── config.json
│       └── adapter.py
└── mcp/
    └── servers.json    # MCP server connections
```

## Integration

- **To Academy:** Model availability info
- **From Academy:** Agent spawn requests
- **To City Hall:** External service status

---

**Status:** Placeholder - awaiting full protocol definition
