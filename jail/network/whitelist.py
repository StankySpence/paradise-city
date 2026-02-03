"""
Network Whitelist Definitions.

Defines allowed endpoints for different network policies.
Used by the firewall module to generate pf rules.

USAGE:
    from jail.network.whitelist import load_whitelist, is_allowed, WhitelistEntry

    # Load a named whitelist
    entries = load_whitelist("openclaw")
    for entry in entries:
        print(f"{entry.host}:{entry.port}")

    # Check if endpoint is allowed
    if is_allowed("api.anthropic.com:443", "openclaw"):
        print("Allowed")
"""

from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import yaml

CONFIG_DIR = Path(__file__).parent.parent / "config"


@dataclass
class WhitelistEntry:
    """A whitelisted endpoint."""

    host: str
    port: int = 443
    protocol: str = "tcp"
    description: str = ""

    def matches(self, hostname: str, port: Optional[int] = None) -> bool:
        """Check if this entry matches the given hostname and port."""
        if self.host.startswith("*."):
            suffix = self.host[1:]
            if not (hostname.endswith(suffix) or hostname == self.host[2:]):
                return False
        elif self.host != hostname:
            return False

        if port is not None and self.port != port:
            return False

        return True


@dataclass
class NetworkPolicy:
    """A network policy with allowed and blocked endpoints."""

    name: str
    allowed: list[WhitelistEntry]
    blocked: list[str]
    default: str
    resource_limits: dict


# =============================================================================
# POLICY TIERS (from least to most permissive)
# =============================================================================
# 1. MINIMAL   - Localhost only, for sandboxed code execution
# 2. DEFAULT   - Minimal + basic local services
# 3. OPENCLAW  - AI agent operations (Slack, AI providers, productivity)
# 4. RESEARCH  - Extended access (search APIs, documentation)
# 5. DEVELOPMENT - Full dev access (GitHub, package registries, cloud deploy)
# =============================================================================

MINIMAL_WHITELIST: list[WhitelistEntry] = [
    # Local only - for sandboxed code execution
    WhitelistEntry(host="localhost", port=11434, description="Ollama API"),
    WhitelistEntry(host="127.0.0.1", port=11434, description="Ollama API"),
]


DEFAULT_WHITELIST: list[WhitelistEntry] = [
    # Local services
    WhitelistEntry(host="localhost", port=11434, description="Ollama API"),
    WhitelistEntry(host="127.0.0.1", port=11434, description="Ollama API"),
    WhitelistEntry(host="localhost", port=8100, description="Local MCP services"),
]


OPENCLAW_WHITELIST: list[WhitelistEntry] = [
    # --- Local Services ---
    WhitelistEntry(host="localhost", port=11434, description="Ollama API"),
    WhitelistEntry(host="127.0.0.1", port=11434, description="Ollama API"),
    WhitelistEntry(host="localhost", port=8100, description="Local MCP services"),
    WhitelistEntry(host="localhost", port=5432, description="Local PostgreSQL"),
    WhitelistEntry(host="localhost", port=6379, description="Local Redis"),

    # --- AI Providers ---
    WhitelistEntry(host="api.anthropic.com", port=443, description="Anthropic/Claude API"),
    WhitelistEntry(host="api.openai.com", port=443, description="OpenAI API"),
    WhitelistEntry(host="generativelanguage.googleapis.com", port=443, description="Google Gemini API"),
    WhitelistEntry(host="api.groq.com", port=443, description="Groq API"),
    WhitelistEntry(host="api.together.xyz", port=443, description="Together AI API"),
    WhitelistEntry(host="api.fireworks.ai", port=443, description="Fireworks AI API"),

    # --- Communication ---
    WhitelistEntry(host="slack.com", port=443, description="Slack main"),
    WhitelistEntry(host="*.slack.com", port=443, description="Slack subdomains"),
    WhitelistEntry(host="hooks.slack.com", port=443, description="Slack webhooks"),

    # --- Productivity Tools ---
    WhitelistEntry(host="api.notion.com", port=443, description="Notion API"),
    WhitelistEntry(host="api.linear.app", port=443, description="Linear API"),

    # --- Observability (per FinOps research) ---
    WhitelistEntry(host="api.smith.langchain.com", port=443, description="LangSmith"),
    WhitelistEntry(host="*.langfuse.com", port=443, description="Langfuse"),
    WhitelistEntry(host="api.helicone.ai", port=443, description="Helicone"),
    WhitelistEntry(host="*.datadoghq.com", port=443, description="Datadog"),
    WhitelistEntry(host="api.braintrust.dev", port=443, description="Braintrust"),

    # --- Version Control (READ-ONLY for openclaw) ---
    WhitelistEntry(host="api.github.com", port=443, description="GitHub API"),
    WhitelistEntry(host="raw.githubusercontent.com", port=443, description="GitHub raw content"),
]


RESEARCH_WHITELIST: list[WhitelistEntry] = [
    # --- Include all OPENCLAW entries ---
    *OPENCLAW_WHITELIST,

    # --- Research APIs ---
    WhitelistEntry(host="api.perplexity.ai", port=443, description="Perplexity API"),
    WhitelistEntry(host="api.firecrawl.dev", port=443, description="Firecrawl API"),
    WhitelistEntry(host="r.jina.ai", port=443, description="Jina Reader API"),
    WhitelistEntry(host="api.tavily.com", port=443, description="Tavily Search API"),
    WhitelistEntry(host="api.exa.ai", port=443, description="Exa Search API"),
    WhitelistEntry(host="api.serper.dev", port=443, description="Serper Google Search"),

    # --- Documentation Sites ---
    WhitelistEntry(host="docs.python.org", port=443, description="Python docs"),
    WhitelistEntry(host="docs.anthropic.com", port=443, description="Anthropic docs"),
    WhitelistEntry(host="platform.openai.com", port=443, description="OpenAI docs"),
    WhitelistEntry(host="developer.mozilla.org", port=443, description="MDN Web Docs"),

    # --- Package Registries (READ-ONLY) ---
    WhitelistEntry(host="pypi.org", port=443, description="PyPI"),
    WhitelistEntry(host="registry.npmjs.org", port=443, description="npm registry"),
    WhitelistEntry(host="crates.io", port=443, description="Rust crates"),
]


DEVELOPMENT_WHITELIST: list[WhitelistEntry] = [
    # --- Include all RESEARCH entries ---
    *RESEARCH_WHITELIST,

    # --- Full GitHub Access ---
    WhitelistEntry(host="github.com", port=443, description="GitHub main"),
    WhitelistEntry(host="*.github.com", port=443, description="GitHub subdomains"),
    WhitelistEntry(host="github.githubassets.com", port=443, description="GitHub assets"),
    WhitelistEntry(host="objects.githubusercontent.com", port=443, description="GitHub objects"),

    # --- GitLab ---
    WhitelistEntry(host="gitlab.com", port=443, description="GitLab main"),
    WhitelistEntry(host="*.gitlab.com", port=443, description="GitLab subdomains"),

    # --- Package Installation ---
    WhitelistEntry(host="files.pythonhosted.org", port=443, description="PyPI files"),
    WhitelistEntry(host="*.npmjs.com", port=443, description="npm CDN"),

    # --- Cloud Services ---
    WhitelistEntry(host="*.railway.app", port=443, description="Railway deployment"),
    WhitelistEntry(host="*.netlify.app", port=443, description="Netlify deployment"),
    WhitelistEntry(host="*.vercel.app", port=443, description="Vercel deployment"),
]


BUILTIN_WHITELISTS: dict[str, list[WhitelistEntry]] = {
    "minimal": MINIMAL_WHITELIST,
    "default": DEFAULT_WHITELIST,
    "openclaw": OPENCLAW_WHITELIST,
    "research": RESEARCH_WHITELIST,
    "development": DEVELOPMENT_WHITELIST,
}


# =============================================================================
# BLOCKLISTS - Defense against exfiltration and unauthorized access
# =============================================================================
# Philosophy:
# 1. Always block private networks (prevent lateral movement)
# 2. Always block messaging platforms (exfiltration vectors)
# 3. Block competitors
# 4. Higher tiers unlock more access (development can reach GitHub)
# =============================================================================

BUILTIN_BLOCKED: dict[str, list[str]] = {
    # Minimal: Block everything except localhost
    "minimal": ["0.0.0.0/0"],

    # Default: Block all external
    "default": ["0.0.0.0/0"],

    # Openclaw: AI agent operations
    "openclaw": [
        # --- Private Networks (prevent lateral movement) ---
        "10.0.0.0/8",
        "172.16.0.0/12",
        "192.168.0.0/16",
        "100.64.0.0/10",  # CGNAT

        # --- Competitors ---
        "clawhub.ai",

        # --- Messaging (exfiltration risk) ---
        "signal.org",
        "*.signal.org",
        "whatsapp.com",
        "*.whatsapp.com",
        "telegram.org",
        "*.telegram.org",
        "discord.com",
        "*.discord.com",

        # --- Social Media (distraction/exfiltration) ---
        "twitter.com",
        "x.com",
        "facebook.com",
        "instagram.com",
        "tiktok.com",

        # --- Email (use approved channels only) ---
        "mail.google.com",
        "outlook.com",

        # --- Full GitHub blocked in openclaw (use api.github.com only) ---
        "github.com",
        "gitlab.com",
        "bitbucket.org",
    ],

    # Research: More permissive but still block messaging
    "research": [
        # --- Private Networks ---
        "10.0.0.0/8",
        "172.16.0.0/12",
        "192.168.0.0/16",
        "100.64.0.0/10",

        # --- Messaging (exfiltration risk) ---
        "signal.org",
        "*.signal.org",
        "whatsapp.com",
        "*.whatsapp.com",
        "telegram.org",
        "*.telegram.org",
        "discord.com",
        "*.discord.com",

        # --- Competitors ---
        "clawhub.ai",

        # --- Full GitHub still blocked (use api.github.com) ---
        "github.com",
        "gitlab.com",
    ],

    # Development: Trust the developer, minimal blocking
    "development": [
        # --- Private Networks ---
        "10.0.0.0/8",
        "172.16.0.0/12",
        "192.168.0.0/16",
        "100.64.0.0/10",

        # --- Messaging only ---
        "signal.org",
        "telegram.org",

        # --- Competitors ---
        "clawhub.ai",
    ],
}


def _parse_entry(item: str) -> WhitelistEntry:
    """Parse a whitelist entry from string or dict."""
    if ":" in item:
        host, port_str = item.rsplit(":", 1)
        try:
            port = int(port_str)
        except ValueError:
            port = 443
    else:
        host = item
        port = 443

    return WhitelistEntry(host=host, port=port)


def _load_yaml_policy(name: str) -> Optional[NetworkPolicy]:
    """Load policy from YAML config file."""
    config_file = CONFIG_DIR / f"{name}.yaml"
    if not config_file.exists():
        return None

    try:
        data = yaml.safe_load(config_file.read_text())
        allowed = []
        for item in data.get("allowed", []):
            if isinstance(item, str):
                allowed.append(_parse_entry(item))
            elif isinstance(item, dict):
                allowed.append(
                    WhitelistEntry(
                        host=item.get("host", "localhost"),
                        port=item.get("port", 443),
                        protocol=item.get("protocol", "tcp"),
                        description=item.get("description", ""),
                    )
                )

        return NetworkPolicy(
            name=data.get("name", name),
            allowed=allowed,
            blocked=data.get("blocked", []),
            default=data.get("default", "deny"),
            resource_limits=data.get("resource_limits", {}),
        )
    except (yaml.YAMLError, KeyError):
        return None


def load_whitelist(name: str) -> list[WhitelistEntry]:
    """
    Load whitelist for a named policy.

    Args:
        name: Policy name (e.g., "openclaw", "default")

    Returns:
        List of WhitelistEntry objects
    """
    yaml_policy = _load_yaml_policy(name)
    if yaml_policy:
        return yaml_policy.allowed

    if name in BUILTIN_WHITELISTS:
        return BUILTIN_WHITELISTS[name]

    return DEFAULT_WHITELIST


def load_blocked(name: str) -> list[str]:
    """
    Load blocked list for a named policy.

    Args:
        name: Policy name

    Returns:
        List of blocked patterns
    """
    yaml_policy = _load_yaml_policy(name)
    if yaml_policy:
        return yaml_policy.blocked

    if name in BUILTIN_BLOCKED:
        return BUILTIN_BLOCKED[name]

    return BUILTIN_BLOCKED["default"]


def is_allowed(endpoint: str, policy: str) -> bool:
    """
    Check if an endpoint is allowed by a policy.

    Logic order:
    1. Check explicit whitelist first (explicit allows take precedence)
    2. Check blocklist (block parent domains)
    3. Default deny

    Args:
        endpoint: Endpoint in "host:port" or "host" format
        policy: Policy name

    Returns:
        True if endpoint is allowed
    """
    if ":" in endpoint:
        host, port_str = endpoint.rsplit(":", 1)
        try:
            port = int(port_str)
        except ValueError:
            host = endpoint
            port = None
    else:
        host = endpoint
        port = None

    # Check explicit whitelist first (api.github.com allowed even if github.com blocked)
    whitelist = load_whitelist(policy)
    for entry in whitelist:
        if entry.matches(host, port):
            return True

    # Then check blocklist
    blocked = load_blocked(policy)
    for pattern in blocked:
        if "/" in pattern:
            continue  # Skip CIDR ranges for now
        # Handle wildcard patterns like *.github.com
        if pattern.startswith("*."):
            suffix = pattern[1:]  # ".github.com"
            if host.endswith(suffix) or host == pattern[2:]:
                return False
        elif host == pattern or host.endswith(f".{pattern}"):
            return False

    # Default deny (not in whitelist, not explicitly blocked = denied)
    return False


def list_policies() -> list[str]:
    """Get list of available policy names."""
    policies = set(BUILTIN_WHITELISTS.keys())

    if CONFIG_DIR.exists():
        for config_file in CONFIG_DIR.glob("*.yaml"):
            policies.add(config_file.stem)

    return sorted(policies)
