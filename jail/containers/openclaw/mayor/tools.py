"""
Mayor Tools - Tools available to OpenClaw Mayor.

These tools wrap the Suggestions API for use with Claude's tool use.
"""

SUGGEST_DIRECTIVE_TOOL = {
    "name": "suggest_directive",
    "description": "Suggest a directive to Control Tower for execution. Control Tower validates and decides whether to execute.",
    "input_schema": {
        "type": "object",
        "properties": {
            "goal": {
                "type": "string",
                "description": "Clear, actionable description of what should be done",
            },
            "target_building": {
                "type": "string",
                "enum": [
                    "factory",
                    "rnd",
                    "testtrack",
                    "repairshop",
                    "postal",
                    "memory",
                    "museum",
                    "infrastructure",
                ],
                "description": "Target building to execute the work",
            },
            "priority": {
                "type": "string",
                "enum": ["P0", "P1", "P2", "P3"],
                "description": "Priority level: P0=critical, P1=high, P2=medium, P3=low",
                "default": "P2",
            },
            "context": {
                "type": "string",
                "description": "Additional context for the suggestion",
            },
            "reasoning": {
                "type": "string",
                "description": "Why this suggestion is important now",
            },
        },
        "required": ["goal", "target_building"],
    },
}

GET_TRUST_STATUS_TOOL = {
    "name": "get_trust_status",
    "description": "Get your current trust level and suggestion statistics from Control Tower",
    "input_schema": {
        "type": "object",
        "properties": {},
        "required": [],
    },
}

MAYOR_TOOLS = [SUGGEST_DIRECTIVE_TOOL, GET_TRUST_STATUS_TOOL]
