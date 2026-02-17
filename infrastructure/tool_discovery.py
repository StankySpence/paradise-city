#!/usr/bin/env python3
"""
Runtime Tool Discovery (Gap 9.1)

Gap 9.1: New Tool Added to Environment
- Agents need to discover newly available tools
- Hot-reload without restarting agents
- Tool capability registry with versioning

This module provides:
1. ToolRegistry: Central registry of available tools
2. ToolWatcher: Monitors for new tools at runtime
3. ToolCapability: Describes what a tool can do

USAGE:
    from infrastructure.tool_discovery import (
        ToolRegistry, ToolWatcher, ToolCapability
    )

    # Register a tool
    registry = ToolRegistry()
    registry.register(ToolCapability(
        name="morph_search",
        description="Fast codebase search",
        category="search",
        capabilities=["code_search", "regex"],
    ))

    # Discover tools at runtime
    watcher = ToolWatcher(registry)
    watcher.start()  # Monitors MCP config, plugin dirs

    # Query available tools
    search_tools = registry.find_by_capability("code_search")
"""

import hashlib
import json
import logging
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Callable, Optional

# Optional watchdog for file system monitoring
try:
    from watchdog.events import FileSystemEventHandler
    from watchdog.observers import Observer

    WATCHDOG_AVAILABLE = True
except ImportError:
    WATCHDOG_AVAILABLE = False
    Observer = None
    FileSystemEventHandler = object  # Fallback base class


# Configuration
REGISTRY_DIR = Path.home() / ".autonomous" / "paradise-city" / "infrastructure" / "tools"
MCP_CONFIG_PATH = Path.home() / ".mcp.json"
TOOL_PLUGIN_DIRS = [
    Path.home() / ".claude" / "tools",
    Path.home() / ".autonomous" / "tools",
]
DISCOVERY_INTERVAL_SECONDS = 30


class ToolStatus(Enum):
    """Status of a tool."""

    AVAILABLE = "available"  # Tool is ready to use
    DEGRADED = "degraded"  # Tool works but with issues
    UNAVAILABLE = "unavailable"  # Tool is down
    UNKNOWN = "unknown"  # Haven't checked yet


class ToolCategory(Enum):
    """Categories of tools."""

    SEARCH = "search"  # Code/file search
    EDIT = "edit"  # File editing
    EXECUTE = "execute"  # Command execution
    RESEARCH = "research"  # Web/doc research
    MEMORY = "memory"  # Knowledge storage
    COMMUNICATION = "communication"  # Human interaction
    ANALYSIS = "analysis"  # Code analysis
    BUILD = "build"  # Build/compile
    TEST = "test"  # Testing
    DEPLOY = "deploy"  # Deployment
    OTHER = "other"


@dataclass
class ToolCapability:
    """Describes a tool's capabilities."""

    name: str
    description: str
    category: ToolCategory
    capabilities: list[str]  # Fine-grained capability tags

    # Source information
    source: str = "manual"  # "mcp", "plugin", "builtin", "manual"
    source_path: Optional[str] = None

    # Status
    status: ToolStatus = ToolStatus.UNKNOWN
    last_checked: Optional[datetime] = None
    health_score: float = 1.0  # 0-1, for routing decisions

    # Version
    version: str = "1.0.0"
    api_version: Optional[str] = None

    # Usage hints
    cost_per_call: float = 0.0  # Estimated cost
    avg_latency_ms: float = 0.0
    rate_limit: Optional[int] = None  # Calls per minute

    # Configuration
    config: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "description": self.description,
            "category": self.category.value
            if isinstance(self.category, ToolCategory)
            else self.category,
            "capabilities": self.capabilities,
            "source": self.source,
            "source_path": self.source_path,
            "status": self.status.value,
            "last_checked": self.last_checked.isoformat() if self.last_checked else None,
            "health_score": self.health_score,
            "version": self.version,
            "api_version": self.api_version,
            "cost_per_call": self.cost_per_call,
            "avg_latency_ms": self.avg_latency_ms,
            "rate_limit": self.rate_limit,
            "config": self.config,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "ToolCapability":
        category = data.get("category", "other")
        if isinstance(category, str):
            try:
                category = ToolCategory(category)
            except ValueError:
                category = ToolCategory.OTHER

        status = data.get("status", "unknown")
        if isinstance(status, str):
            try:
                status = ToolStatus(status)
            except ValueError:
                status = ToolStatus.UNKNOWN

        return cls(
            name=data["name"],
            description=data.get("description", ""),
            category=category,
            capabilities=data.get("capabilities", []),
            source=data.get("source", "manual"),
            source_path=data.get("source_path"),
            status=status,
            last_checked=datetime.fromisoformat(data["last_checked"])
            if data.get("last_checked")
            else None,
            health_score=data.get("health_score", 1.0),
            version=data.get("version", "1.0.0"),
            api_version=data.get("api_version"),
            cost_per_call=data.get("cost_per_call", 0.0),
            avg_latency_ms=data.get("avg_latency_ms", 0.0),
            rate_limit=data.get("rate_limit"),
            config=data.get("config", {}),
        )


class ToolRegistry:
    """
    Central registry of available tools.

    Provides:
    - Tool registration and deregistration
    - Capability-based tool discovery
    - Tool status tracking
    - Persistence to disk
    """

    def __init__(
        self,
        registry_dir: Optional[Path] = None,
        logger: Optional[logging.Logger] = None,
    ):
        self.registry_dir = registry_dir or REGISTRY_DIR
        self.registry_dir.mkdir(parents=True, exist_ok=True)
        self.logger = logger or logging.getLogger("paradise.tool_registry")

        self._tools: dict[str, ToolCapability] = {}
        self._lock = threading.Lock()
        self._callbacks: list[Callable[[str, ToolCapability, str], None]] = []

        self._load()

    def _load(self) -> None:
        """Load registry from disk."""
        registry_file = self.registry_dir / "registry.json"
        if registry_file.exists():
            try:
                data = json.loads(registry_file.read_text())
                for tool_data in data.get("tools", []):
                    tool = ToolCapability.from_dict(tool_data)
                    self._tools[tool.name] = tool
            except Exception as e:
                self.logger.warning(f"Failed to load registry: {e}")

    def _save(self) -> None:
        """Save registry to disk."""
        registry_file = self.registry_dir / "registry.json"
        data = {
            "version": "1.0",
            "updated_at": datetime.now(timezone.utc).isoformat(),
            "tools": [t.to_dict() for t in self._tools.values()],
        }
        tmp_path = registry_file.with_suffix(".tmp")
        tmp_path.write_text(json.dumps(data, indent=2))
        tmp_path.rename(registry_file)

    def register(self, tool: ToolCapability) -> bool:
        """
        Register a tool.

        Returns:
            True if tool was newly registered, False if updated
        """
        with self._lock:
            is_new = tool.name not in self._tools
            self._tools[tool.name] = tool
            self._save()

            action = "registered" if is_new else "updated"
            self.logger.info(f"Tool {action}: {tool.name}")

            # Notify callbacks
            for callback in self._callbacks:
                try:
                    callback(tool.name, tool, action)
                except Exception as e:
                    self.logger.warning(f"Callback failed: {e}")

            return is_new

    def deregister(self, tool_name: str) -> bool:
        """
        Remove a tool from registry.

        Returns:
            True if tool was removed
        """
        with self._lock:
            if tool_name in self._tools:
                tool = self._tools.pop(tool_name)
                self._save()
                self.logger.info(f"Tool deregistered: {tool_name}")

                # Notify callbacks
                for callback in self._callbacks:
                    try:
                        callback(tool_name, tool, "deregistered")
                    except Exception as e:
                        self.logger.warning(f"Callback failed: {e}")

                return True
            return False

    def get(self, tool_name: str) -> Optional[ToolCapability]:
        """Get a tool by name."""
        with self._lock:
            return self._tools.get(tool_name)

    def list_all(self) -> list[ToolCapability]:
        """List all registered tools."""
        with self._lock:
            return list(self._tools.values())

    def find_by_capability(self, capability: str) -> list[ToolCapability]:
        """Find tools with a specific capability."""
        with self._lock:
            return [t for t in self._tools.values() if capability in t.capabilities]

    def find_by_category(self, category: ToolCategory) -> list[ToolCapability]:
        """Find tools in a category."""
        with self._lock:
            return [t for t in self._tools.values() if t.category == category]

    def find_available(self) -> list[ToolCapability]:
        """Find all available tools."""
        with self._lock:
            return [t for t in self._tools.values() if t.status == ToolStatus.AVAILABLE]

    def update_status(
        self,
        tool_name: str,
        status: ToolStatus,
        health_score: Optional[float] = None,
    ) -> bool:
        """Update a tool's status."""
        with self._lock:
            if tool_name in self._tools:
                self._tools[tool_name].status = status
                self._tools[tool_name].last_checked = datetime.now(timezone.utc)
                if health_score is not None:
                    self._tools[tool_name].health_score = health_score
                self._save()
                return True
            return False

    def on_change(self, callback: Callable[[str, ToolCapability, str], None]) -> None:
        """
        Register callback for tool changes.

        Callback receives: (tool_name, tool, action)
        action is one of: "registered", "updated", "deregistered"
        """
        self._callbacks.append(callback)

    def get_stats(self) -> dict:
        """Get registry statistics."""
        with self._lock:
            by_category = {}
            by_status = {}

            for tool in self._tools.values():
                cat = (
                    tool.category.value
                    if isinstance(tool.category, ToolCategory)
                    else tool.category
                )
                by_category[cat] = by_category.get(cat, 0) + 1

                stat = tool.status.value
                by_status[stat] = by_status.get(stat, 0) + 1

            return {
                "total_tools": len(self._tools),
                "by_category": by_category,
                "by_status": by_status,
            }


class MCPConfigHandler(FileSystemEventHandler):
    """Watches MCP config file for changes."""

    def __init__(self, registry: ToolRegistry, logger: logging.Logger):
        self.registry = registry
        self.logger = logger
        self._last_hash: Optional[str] = None

    def on_modified(self, event):
        if event.src_path.endswith(".mcp.json"):
            self._reload_mcp_config(Path(event.src_path))

    def _reload_mcp_config(self, config_path: Path) -> None:
        """Reload MCP config and update registry."""
        if not config_path.exists():
            return

        try:
            content = config_path.read_text()
            content_hash = hashlib.md5(content.encode()).hexdigest()

            # Skip if unchanged
            if content_hash == self._last_hash:
                return
            self._last_hash = content_hash

            config = json.loads(content)
            self._process_mcp_config(config)

        except Exception as e:
            self.logger.warning(f"Failed to reload MCP config: {e}")

    def _process_mcp_config(self, config: dict) -> None:
        """Process MCP config and register tools."""
        # MCP servers are defined in mcpServers
        servers = config.get("mcpServers", {})

        for server_name, server_config in servers.items():
            # Create tool capability from server config
            tool = ToolCapability(
                name=f"mcp_{server_name}",
                description=f"MCP server: {server_name}",
                category=self._guess_category(server_name),
                capabilities=self._guess_capabilities(server_name, server_config),
                source="mcp",
                source_path=str(MCP_CONFIG_PATH),
                status=ToolStatus.AVAILABLE,
                config=server_config,
            )

            self.registry.register(tool)
            self.logger.info(f"Discovered MCP tool: {server_name}")

    def _guess_category(self, server_name: str) -> ToolCategory:
        """Guess tool category from server name."""
        name_lower = server_name.lower()

        if any(x in name_lower for x in ["search", "grep", "find"]):
            return ToolCategory.SEARCH
        elif any(x in name_lower for x in ["edit", "write", "morph"]):
            return ToolCategory.EDIT
        elif any(x in name_lower for x in ["web", "fetch", "research"]):
            return ToolCategory.RESEARCH
        elif any(x in name_lower for x in ["memory", "cognee", "knowledge"]):
            return ToolCategory.MEMORY
        elif any(x in name_lower for x in ["slack", "email", "notification"]):
            return ToolCategory.COMMUNICATION
        elif any(x in name_lower for x in ["git", "github"]):
            return ToolCategory.BUILD
        elif any(x in name_lower for x in ["test", "pytest"]):
            return ToolCategory.TEST
        elif any(x in name_lower for x in ["bash", "shell", "exec"]):
            return ToolCategory.EXECUTE

        return ToolCategory.OTHER

    def _guess_capabilities(self, server_name: str, config: dict) -> list[str]:
        """Guess capabilities from server config."""
        capabilities = []
        name_lower = server_name.lower()

        # Add capabilities based on name
        if "search" in name_lower:
            capabilities.append("code_search")
        if "grep" in name_lower:
            capabilities.append("regex_search")
        if "edit" in name_lower:
            capabilities.append("file_edit")
        if "web" in name_lower or "fetch" in name_lower:
            capabilities.append("web_access")
        if "git" in name_lower:
            capabilities.extend(["version_control", "code_history"])
        if "playwright" in name_lower:
            capabilities.extend(["browser_automation", "web_scraping"])

        # Add generic capability
        capabilities.append(server_name.replace("-", "_"))

        return capabilities


class PluginWatcher:
    """Watches plugin directories for new tools."""

    def __init__(
        self,
        registry: ToolRegistry,
        plugin_dirs: list[Path],
        logger: logging.Logger,
    ):
        self.registry = registry
        self.plugin_dirs = plugin_dirs
        self.logger = logger
        self._known_plugins: set[str] = set()

    def scan(self) -> int:
        """
        Scan plugin directories for tools.

        Returns:
            Number of new tools discovered
        """
        discovered = 0

        for plugin_dir in self.plugin_dirs:
            if not plugin_dir.exists():
                continue

            # Look for tool definition files
            for tool_file in plugin_dir.glob("*.tool.json"):
                try:
                    if str(tool_file) in self._known_plugins:
                        continue

                    data = json.loads(tool_file.read_text())
                    tool = ToolCapability.from_dict(data)
                    tool.source = "plugin"
                    tool.source_path = str(tool_file)

                    if self.registry.register(tool):
                        discovered += 1
                        self.logger.info(f"Discovered plugin tool: {tool.name}")

                    self._known_plugins.add(str(tool_file))

                except Exception as e:
                    self.logger.warning(f"Failed to load plugin {tool_file}: {e}")

            # Look for Python tool modules
            for py_file in plugin_dir.glob("*_tool.py"):
                tool_name = py_file.stem.replace("_tool", "")
                if tool_name in [t.name for t in self.registry.list_all()]:
                    continue

                # Create basic capability entry
                tool = ToolCapability(
                    name=tool_name,
                    description=f"Python tool: {tool_name}",
                    category=ToolCategory.OTHER,
                    capabilities=[tool_name],
                    source="plugin",
                    source_path=str(py_file),
                    status=ToolStatus.UNKNOWN,
                )

                if self.registry.register(tool):
                    discovered += 1

        return discovered


class ToolWatcher:
    """
    Watches for new tools at runtime.

    Monitors:
    - MCP config file changes
    - Plugin directories
    - Builtin tool updates
    """

    def __init__(
        self,
        registry: ToolRegistry,
        mcp_config_path: Path = MCP_CONFIG_PATH,
        plugin_dirs: Optional[list[Path]] = None,
        logger: Optional[logging.Logger] = None,
    ):
        self.registry = registry
        self.mcp_config_path = mcp_config_path
        self.plugin_dirs = plugin_dirs or TOOL_PLUGIN_DIRS
        self.logger = logger or logging.getLogger("paradise.tool_watcher")

        self._observer: Optional[Observer] = None
        self._running = False
        self._scan_thread: Optional[threading.Thread] = None

        # Handlers
        self._mcp_handler = MCPConfigHandler(registry, self.logger)
        self._plugin_watcher = PluginWatcher(registry, self.plugin_dirs, self.logger)

    def start(self) -> None:
        """Start watching for tool changes."""
        if self._running:
            return

        self._running = True

        # Initial scan
        self._initial_scan()

        # Watch MCP config (if watchdog available)
        if WATCHDOG_AVAILABLE and Observer is not None:
            self._observer = Observer()
            if self.mcp_config_path.exists():
                self._observer.schedule(
                    self._mcp_handler,
                    str(self.mcp_config_path.parent),
                    recursive=False,
                )
            self._observer.start()
            self.logger.info("Tool watcher started (with file system monitoring)")
        else:
            self.logger.info("Tool watcher started (polling mode - install watchdog for real-time)")

        # Start periodic plugin scan
        self._scan_thread = threading.Thread(target=self._periodic_scan, daemon=True)
        self._scan_thread.start()

    def stop(self) -> None:
        """Stop watching."""
        self._running = False
        if self._observer and WATCHDOG_AVAILABLE:
            self._observer.stop()
            self._observer.join()
        self.logger.info("Tool watcher stopped")

    def _initial_scan(self) -> None:
        """Perform initial tool discovery."""
        # Load MCP config
        if self.mcp_config_path.exists():
            self._mcp_handler._reload_mcp_config(self.mcp_config_path)

        # Scan plugins
        discovered = self._plugin_watcher.scan()
        self.logger.info(f"Initial scan: {discovered} plugins discovered")

        # Register builtin tools
        self._register_builtins()

    def _register_builtins(self) -> None:
        """Register Paradise City builtin tools."""
        builtins = [
            ToolCapability(
                name="postal",
                description="Cross-building handoff service",
                category=ToolCategory.COMMUNICATION,
                capabilities=["handoff", "routing", "tracking"],
                source="builtin",
            ),
            ToolCapability(
                name="memory",
                description="Cognee-powered knowledge management",
                category=ToolCategory.MEMORY,
                capabilities=["semantic_search", "knowledge_graph", "learning"],
                source="builtin",
            ),
            ToolCapability(
                name="dispatch",
                description="Agent dispatch and coordination",
                category=ToolCategory.EXECUTE,
                capabilities=["agent_spawn", "task_routing", "coordination"],
                source="builtin",
            ),
            ToolCapability(
                name="escalation",
                description="Human escalation system",
                category=ToolCategory.COMMUNICATION,
                capabilities=["notification", "approval", "human_in_loop"],
                source="builtin",
            ),
        ]

        for tool in builtins:
            tool.status = ToolStatus.AVAILABLE
            self.registry.register(tool)

    def _periodic_scan(self) -> None:
        """Periodically scan for new tools."""
        while self._running:
            time.sleep(DISCOVERY_INTERVAL_SECONDS)
            if not self._running:
                break

            try:
                # Scan plugins
                discovered = self._plugin_watcher.scan()
                if discovered:
                    self.logger.info(f"Discovered {discovered} new plugin(s)")

                # Re-check MCP config
                if self.mcp_config_path.exists():
                    self._mcp_handler._reload_mcp_config(self.mcp_config_path)

            except Exception as e:
                self.logger.warning(f"Periodic scan error: {e}")

    def force_scan(self) -> dict:
        """
        Force an immediate scan for new tools.

        Returns:
            Dict with scan results
        """
        results = {"mcp_tools": 0, "plugins": 0}

        # Reload MCP
        if self.mcp_config_path.exists():
            before = len(self.registry.list_all())
            self._mcp_handler._reload_mcp_config(self.mcp_config_path)
            results["mcp_tools"] = len(self.registry.list_all()) - before

        # Scan plugins
        results["plugins"] = self._plugin_watcher.scan()

        return results


# Global instances
_registry: Optional[ToolRegistry] = None
_watcher: Optional[ToolWatcher] = None


def get_tool_registry() -> ToolRegistry:
    """Get or create global tool registry."""
    global _registry
    if _registry is None:
        _registry = ToolRegistry()
    return _registry


def get_tool_watcher() -> ToolWatcher:
    """Get or create global tool watcher."""
    global _watcher, _registry
    if _watcher is None:
        if _registry is None:
            _registry = ToolRegistry()
        _watcher = ToolWatcher(_registry)
    return _watcher


def main():
    """CLI entry point."""
    import argparse

    parser = argparse.ArgumentParser(description="Tool Discovery Manager")
    parser.add_argument(
        "command", choices=["list", "scan", "status", "watch"], help="Command to run"
    )
    parser.add_argument("--category", "-c", help="Filter by category")
    parser.add_argument("--capability", help="Filter by capability")
    parser.add_argument("--verbose", "-v", action="store_true")

    args = parser.parse_args()

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
    )

    registry = get_tool_registry()

    if args.command == "list":
        if args.category:
            try:
                cat = ToolCategory(args.category)
                tools = registry.find_by_category(cat)
            except ValueError:
                print(f"Unknown category: {args.category}")
                return
        elif args.capability:
            tools = registry.find_by_capability(args.capability)
        else:
            tools = registry.list_all()

        if tools:
            for tool in tools:
                status_marker = {
                    "available": "+",
                    "degraded": "~",
                    "unavailable": "-",
                    "unknown": "?",
                }
                marker = status_marker.get(tool.status.value, "?")
                print(
                    f"[{marker}] {tool.name} ({tool.category.value if isinstance(tool.category, ToolCategory) else tool.category})"
                )
                print(f"    {tool.description}")
                print(f"    Capabilities: {', '.join(tool.capabilities)}")
                print(f"    Source: {tool.source}")
                print()
        else:
            print("No tools found")

    elif args.command == "scan":
        watcher = get_tool_watcher()
        results = watcher.force_scan()
        print("Scan complete:")
        print(f"  MCP tools: {results['mcp_tools']}")
        print(f"  Plugins: {results['plugins']}")

    elif args.command == "status":
        stats = registry.get_stats()
        print(json.dumps(stats, indent=2))

    elif args.command == "watch":
        print("Starting tool watcher (Ctrl+C to stop)...")
        watcher = get_tool_watcher()

        def on_change(name, tool, action):
            print(f"[{action}] {name}: {tool.description}")

        registry.on_change(on_change)
        watcher.start()

        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            watcher.stop()
            print("\nWatcher stopped")


if __name__ == "__main__":
    main()
