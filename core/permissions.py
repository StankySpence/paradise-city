"""Tool permission enforcement per agent."""

from dataclasses import dataclass, field


@dataclass
class AgentPermissions:
    agent_id: str
    allowed_tools: set[str] = field(default_factory=set)
    denied_tools: set[str] = field(default_factory=set)

    def can_use(self, tool: str) -> bool:
        if tool in self.denied_tools:
            return False
        if self.allowed_tools:
            return tool in self.allowed_tools
        return True


PERMISSIONS: dict[str, AgentPermissions] = {
    "mcavoy": AgentPermissions(
        agent_id="mcavoy",
        allowed_tools={"web_search", "rss_fetch", "tts_generate", "discord_post", "ollama_query"},
        denied_tools={"shell_exec", "file_write", "git_push"},
    ),
    "cassandra": AgentPermissions(
        agent_id="cassandra",
        allowed_tools={"task_query", "health_check", "discord_post", "ollama_query", "calendar_read"},
        denied_tools={"shell_exec", "git_push"},
    ),
    "dj": AgentPermissions(
        agent_id="dj",
        allowed_tools={"audio_process", "tts_generate", "discord_post", "ollama_query"},
        denied_tools={"shell_exec", "git_push", "web_search"},
    ),
}


def check_permission(agent_id: str, tool: str) -> bool:
    perms = PERMISSIONS.get(agent_id)
    if perms is None:
        return False
    return perms.can_use(tool)
