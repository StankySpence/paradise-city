"""
Container Security Policy Definitions.

Defines security policies for containerized workloads including:
- Capability restrictions
- Resource limits
- Security options

USAGE:
    from jail.containers.policies import get_policy, SecurityPolicy, ResourceLimits

    # Get a named policy
    policy = get_policy("openclaw")

    # Access policy settings
    print(policy.cap_drop)  # Capabilities to drop
    print(policy.resource_limits.memory)  # Memory limit

    # Build docker security options
    security_opts = policy.security_options()
"""

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class ResourceLimits:
    """Resource constraints for containers."""

    memory: str = "2G"
    memory_swap: str = "2G"
    cpus: float = 1.0
    cpu_shares: int = 1024
    pids_limit: int = 100
    disk_quota: str = "5G"

    def to_docker_args(self) -> list[str]:
        """Convert to Docker CLI arguments."""
        return [
            "--memory",
            self.memory,
            "--memory-swap",
            self.memory_swap,
            "--cpus",
            str(self.cpus),
            "--cpu-shares",
            str(self.cpu_shares),
            "--pids-limit",
            str(self.pids_limit),
        ]


@dataclass
class SecurityPolicy:
    """Security policy for container execution."""

    name: str
    description: str

    cap_drop: list[str] = field(default_factory=lambda: ["ALL"])
    cap_add: list[str] = field(default_factory=list)

    no_new_privileges: bool = True
    read_only_rootfs: bool = True
    user: str = "65534:65534"

    seccomp_profile: str = "default"
    apparmor_profile: Optional[str] = None

    network_policy: str = "default"

    resource_limits: ResourceLimits = field(default_factory=ResourceLimits)

    allowed_mounts: list[str] = field(default_factory=list)
    env_whitelist: list[str] = field(default_factory=list)

    def security_options(self) -> list[str]:
        """Generate docker security options."""
        opts = []

        if self.no_new_privileges:
            opts.append("no-new-privileges:true")

        if self.seccomp_profile and self.seccomp_profile != "unconfined":
            if self.seccomp_profile == "default":
                pass
            else:
                opts.append(f"seccomp={self.seccomp_profile}")

        if self.apparmor_profile:
            opts.append(f"apparmor={self.apparmor_profile}")

        return opts

    def to_docker_args(self) -> list[str]:
        """Convert policy to Docker CLI arguments."""
        args = []

        for cap in self.cap_drop:
            args.extend(["--cap-drop", cap])

        for cap in self.cap_add:
            args.extend(["--cap-add", cap])

        for opt in self.security_options():
            args.extend(["--security-opt", opt])

        if self.read_only_rootfs:
            args.append("--read-only")

        if self.user:
            args.extend(["--user", self.user])

        args.extend(self.resource_limits.to_docker_args())

        return args


# =============================================================================
# SECURITY POLICY TIERS
# =============================================================================
# Aligned with network whitelist tiers from jail/network/whitelist.py
# Based on OWASP Top 10 for LLM Applications (2025) and Framework Analysis
# =============================================================================

MINIMAL_POLICY = SecurityPolicy(
    name="minimal",
    description="Maximum restriction - localhost only, for sandboxed code execution",
    cap_drop=["ALL"],
    cap_add=[],
    no_new_privileges=True,
    read_only_rootfs=True,
    user="65534:65534",
    network_policy="minimal",
    resource_limits=ResourceLimits(
        memory="512M",
        memory_swap="512M",
        cpus=0.25,
        cpu_shares=256,
        pids_limit=20,
        disk_quota="1G",
    ),
    allowed_mounts=[],
    env_whitelist=["PATH", "HOME"],
)


DEFAULT_POLICY = SecurityPolicy(
    name="default",
    description="Basic restriction - localhost + local services",
    cap_drop=["ALL"],
    cap_add=[],
    no_new_privileges=True,
    read_only_rootfs=True,
    user="65534:65534",
    network_policy="default",
    resource_limits=ResourceLimits(
        memory="1G",
        memory_swap="1G",
        cpus=0.5,
        cpu_shares=512,
        pids_limit=50,
        disk_quota="2G",
    ),
    allowed_mounts=[],
    env_whitelist=["PATH", "HOME", "LANG"],
)


OPENCLAW_POLICY = SecurityPolicy(
    name="openclaw",
    description="AI agent operations - Slack, AI providers, productivity tools, observability",
    cap_drop=["ALL"],
    cap_add=["NET_BIND_SERVICE"],
    no_new_privileges=True,
    read_only_rootfs=True,
    user="65534:65534",
    network_policy="openclaw",
    resource_limits=ResourceLimits(
        memory="4G",
        memory_swap="4G",
        cpus=2.0,
        cpu_shares=1024,
        pids_limit=100,
        disk_quota="10G",
    ),
    allowed_mounts=["/tmp/jail-work"],
    env_whitelist=[
        "PATH",
        "HOME",
        "LANG",
        # AI Providers
        "ANTHROPIC_API_KEY",
        "OPENAI_API_KEY",
        "GOOGLE_API_KEY",
        "GROQ_API_KEY",
        "TOGETHER_API_KEY",
        "FIREWORKS_API_KEY",
        # Communication
        "SLACK_TOKEN",
        "SLACK_BOT_TOKEN",
        # Productivity
        "NOTION_TOKEN",
        "LINEAR_API_KEY",
        # Observability (per FinOps research)
        "LANGCHAIN_API_KEY",
        "LANGFUSE_SECRET_KEY",
        "LANGFUSE_PUBLIC_KEY",
        "HELICONE_API_KEY",
        "DATADOG_API_KEY",
        "BRAINTRUST_API_KEY",
        # Local
        "OLLAMA_HOST",
        # GitHub (API only in openclaw)
        "GITHUB_TOKEN",
    ],
)


RESEARCH_POLICY = SecurityPolicy(
    name="research",
    description="Extended network for research - includes search APIs, documentation, package registries",
    cap_drop=["ALL"],
    cap_add=["NET_BIND_SERVICE"],
    no_new_privileges=True,
    read_only_rootfs=True,
    user="65534:65534",
    network_policy="research",
    resource_limits=ResourceLimits(
        memory="8G",
        memory_swap="8G",
        cpus=4.0,
        cpu_shares=2048,
        pids_limit=200,
        disk_quota="20G",
    ),
    allowed_mounts=["/tmp/jail-work", "/tmp/jail-cache"],
    env_whitelist=[
        # Include all OPENCLAW vars
        "PATH",
        "HOME",
        "LANG",
        "ANTHROPIC_API_KEY",
        "OPENAI_API_KEY",
        "GOOGLE_API_KEY",
        "GROQ_API_KEY",
        "TOGETHER_API_KEY",
        "FIREWORKS_API_KEY",
        "SLACK_TOKEN",
        "SLACK_BOT_TOKEN",
        "NOTION_TOKEN",
        "LINEAR_API_KEY",
        "LANGCHAIN_API_KEY",
        "LANGFUSE_SECRET_KEY",
        "LANGFUSE_PUBLIC_KEY",
        "HELICONE_API_KEY",
        "DATADOG_API_KEY",
        "BRAINTRUST_API_KEY",
        "OLLAMA_HOST",
        "GITHUB_TOKEN",
        # Research-specific
        "PERPLEXITY_API_KEY",
        "FIRECRAWL_API_KEY",
        "TAVILY_API_KEY",
        "EXA_API_KEY",
        "SERPER_API_KEY",
    ],
)


DEVELOPMENT_POLICY = SecurityPolicy(
    name="development",
    description="Full development access - GitHub, package registries, cloud deployments",
    cap_drop=["ALL"],
    cap_add=["NET_BIND_SERVICE", "SYS_PTRACE"],  # SYS_PTRACE for debugging
    no_new_privileges=True,
    read_only_rootfs=False,  # May need to write for builds
    user="65534:65534",
    network_policy="development",
    resource_limits=ResourceLimits(
        memory="16G",
        memory_swap="16G",
        cpus=8.0,
        cpu_shares=4096,
        pids_limit=500,
        disk_quota="50G",
    ),
    allowed_mounts=["/tmp/jail-work", "/tmp/jail-cache", "/tmp/jail-build"],
    env_whitelist=[
        # Include all RESEARCH vars
        "PATH",
        "HOME",
        "LANG",
        "TERM",
        "ANTHROPIC_API_KEY",
        "OPENAI_API_KEY",
        "GOOGLE_API_KEY",
        "GROQ_API_KEY",
        "TOGETHER_API_KEY",
        "FIREWORKS_API_KEY",
        "SLACK_TOKEN",
        "SLACK_BOT_TOKEN",
        "NOTION_TOKEN",
        "LINEAR_API_KEY",
        "LANGCHAIN_API_KEY",
        "LANGFUSE_SECRET_KEY",
        "LANGFUSE_PUBLIC_KEY",
        "HELICONE_API_KEY",
        "DATADOG_API_KEY",
        "BRAINTRUST_API_KEY",
        "OLLAMA_HOST",
        "PERPLEXITY_API_KEY",
        "FIRECRAWL_API_KEY",
        "TAVILY_API_KEY",
        "EXA_API_KEY",
        "SERPER_API_KEY",
        # Development-specific
        "GITHUB_TOKEN",
        "NPM_TOKEN",
        "RAILWAY_TOKEN",
        "NETLIFY_AUTH_TOKEN",
        "VERCEL_TOKEN",
        # Build tools
        "NODE_ENV",
        "PYTHON_ENV",
        "CI",
    ],
)


POLICIES: dict[str, SecurityPolicy] = {
    "minimal": MINIMAL_POLICY,
    "default": DEFAULT_POLICY,
    "openclaw": OPENCLAW_POLICY,
    "research": RESEARCH_POLICY,
    "development": DEVELOPMENT_POLICY,
}


def get_policy(name: str) -> SecurityPolicy:
    """
    Get a security policy by name.

    Args:
        name: Policy name

    Returns:
        SecurityPolicy instance

    Raises:
        ValueError: If policy not found
    """
    if name not in POLICIES:
        raise ValueError(f"Unknown policy: {name}. Available: {list(POLICIES.keys())}")
    return POLICIES[name]


def list_policies() -> list[str]:
    """Get list of available policy names."""
    return list(POLICIES.keys())


def register_policy(policy: SecurityPolicy) -> None:
    """Register a custom security policy."""
    POLICIES[policy.name] = policy
