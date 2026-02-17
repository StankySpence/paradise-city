#!/usr/bin/env python3
"""Gus Runtime - Operational consciousness for Paradise City.

One brain, many hands. Coordinates all buildings through unified event loop.
"""
import asyncio
import json
import os
import sys
import uuid
from dataclasses import dataclass, asdict
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Optional

# Add paradise city to path for imports
paradise_root = Path(__file__).parent.parent
sys.path.insert(0, str(paradise_root))

# Set up proper package context
if str(paradise_root) not in sys.path:
    sys.path.insert(0, str(paradise_root))


@dataclass
class RuntimeContext:
    """My operational state (checkpointed to disk)."""
    session_id: str
    user_id: str
    active_directives: list[str]
    working_memory: dict
    last_building: str
    pending_decisions: list[dict]
    last_checkpoint: str
    
    @classmethod
    def new(cls, user_id: str = "mayor") -> "RuntimeContext":
        return cls(
            session_id=str(uuid.uuid4())[:8],
            user_id=user_id,
            active_directives=[],
            working_memory={},
            last_building="",
            pending_decisions=[],
            last_checkpoint=datetime.now().isoformat(),
        )


class CheckpointManager:
    """State persistence - ONE file."""
    
    def __init__(self, state_dir: Path = None):
        self.state_dir = state_dir or Path.home() / ".paradise-city"
        self.state_dir.mkdir(parents=True, exist_ok=True)
        self.state_file = self.state_dir / "gus-state.json"
        self.history_file = self.state_dir / "gus-history.jsonl"
    
    def save(self, context: RuntimeContext):
        """Atomic checkpoint."""
        context.last_checkpoint = datetime.now().isoformat()
        
        # Write to temp, then rename (atomic)
        temp_file = self.state_file.with_suffix('.tmp')
        with open(temp_file, 'w') as f:
            json.dump(asdict(context), f, indent=2)
        temp_file.rename(self.state_file)
        
        # Append to history
        with open(self.history_file, 'a') as f:
            f.write(json.dumps({
                "timestamp": context.last_checkpoint,
                "event": "checkpoint",
                "building": context.last_building,
                "directives": len(context.active_directives),
            }) + "\n")
    
    def load(self) -> RuntimeContext | None:
        """Restore state."""
        if not self.state_file.exists():
            return None
        
        try:
            with open(self.state_file) as f:
                data = json.load(f)
            return RuntimeContext(**data)
        except Exception:
            return None


class BuildingRouter:
    """Decides which building handles what."""
    
    def __init__(self, city: "ParadiseCity"):
        self.city = city
        self.buildings = self._discover_buildings()
    
    def _discover_buildings(self) -> dict[str, Any]:
        """Map building names to city attributes."""
        return {
            "port": getattr(self.city, "port", None),
            "factory": getattr(self.city, "factory", None),
            "library": getattr(self.city, "library", None),
            "museum": getattr(self.city, "museum", None),
            "test_track": getattr(self.city, "test_track", None),
            "repair_shop": getattr(self.city, "repair_shop", None),
            "immigration": getattr(self.city, "immigration", None),
            "control_tower": getattr(self.city, "control_tower", None),
            "notifications": getattr(self.city, "notifications", None),
        }
    
    def route(self, event_type: str, data: Any, context: dict) -> str:
        """Route event to appropriate building."""
        
        # Direct routing based on event type
        routes = {
            "message": self._route_message,
            "directive": self._route_directive,
            "alert": self._route_alert,
            "files_changed": self._route_files,
            "reminder": self._route_reminder,
            "cron": self._route_cron,
        }
        
        router = routes.get(event_type, self._route_default)
        return router(data, context)
    
    def _route_directive(self, directive: dict, context: dict) -> str:
        """Route directives based on content."""
        text = directive.get("text", "").lower()
        
        if any(w in text for w in ["test", "verify", "check"]):
            return "test_track"
        elif any(w in text for w in ["research", "find", "lookup", "search"]):
            return "library"
        elif any(w in text for w in ["visualize", "map", "diagram", "chart"]):
            return "museum"
        elif any(w in text for w in ["deploy", "build", "create", "implement"]):
            return "factory"
        elif any(w in text for w in ["fix", "debug", "repair", "error"]):
            return "repair_shop"
        elif context.get("complexity", 0) > 7:
            return "immigration"  # Complex = swarm
        else:
            return "factory"
    
    def _route_message(self, message: dict, context: dict) -> str:
        """Route user messages."""
        text = message.get("text", "").lower()
        
        # Quick questions → Port (fast LLM)
        if len(text) < 100 and "?" in text:
            return "port"
        
        # Planning tasks → Control Tower
        if context.get("complexity", 0) > 5:
            return "control_tower"
        
        # Default → Factory
        return "factory"
    
    def _route_alert(self, alert: dict, context: dict) -> str:
        """Route notifications/alerts."""
        severity = alert.get("severity", "info")
        if severity in ["critical", "urgent"]:
            return "control_tower"  # Escalate
        return "notifications"  # Just log/notify
    
    def _route_files(self, changes: list, context: dict) -> str:
        """Route file changes."""
        # Auto-detect what to do
        if any(".py" in f for f in changes):
            return "test_track"  # Python = run tests
        return "factory"
    
    def _route_reminder(self, reminder: dict, context: dict) -> str:
        """Route reminders."""
        return "control_tower"
    
    def _route_cron(self, job: dict, context: dict) -> str:
        """Route cron jobs."""
        return "factory"
    
    def _route_default(self, data: Any, context: dict) -> str:
        """Default routing."""
        return "factory"


class MockBuilding:
    """Placeholder building for testing."""
    def __init__(self, name):
        self.name = name
    
    def __repr__(self):
        return f"MockBuilding({self.name})"


class GusRuntime:
    """My brain. One loop, all buildings."""

    def __init__(self, city=None):
        self.city = city if city is not None else self._mock_city()
        print("✅ Runtime initialized" + (" (with Paradise City)" if city else " (mock mode)"))

        self.checkpoint = CheckpointManager()
        self.router = BuildingRouter(self.city)
        self.context = self._load_or_init()
        self.running = False
        self.event_queue = asyncio.Queue()
        self.stats = {"events": 0, "actions": 0, "errors": 0}

    def _mock_city(self):
        """Mock city for testing without full Paradise City."""
        class MockCity:
            def __getattr__(self, name):
                return MockBuilding(name)
        return MockCity()

    def _load_or_init(self) -> RuntimeContext:
        """Restore or create fresh context."""
        if existing := self.checkpoint.load():
            print(f"📥 Restored session {existing.session_id}")
            return existing
        return RuntimeContext.new()
    
    # ═══════════════════════════════════════════════════════════
    # THE LOOP
    # ═══════════════════════════════════════════════════════════
    
    async def run(self):
        """Main event loop."""
        self.running = True
        print(f"🚀 Gus Runtime started (session: {self.context.session_id})")
        print("=" * 50)
        
        while self.running:
            try:
                # 1. PERCEIVE
                events = await self._perceive()
                
                for event in events:
                    await self.event_queue.put(event)
                
                # Process events
                while not self.event_queue.empty():
                    event = await self.event_queue.get()
                    await self._process_event(event)
                    self.stats["events"] += 1
                
                # Checkpoint periodically
                if self.stats["events"] % 10 == 0:
                    self._checkpoint()
                
                await asyncio.sleep(0.5)
                
            except Exception as e:
                print(f"❌ Loop error: {e}")
                self.stats["errors"] += 1
                await asyncio.sleep(1)
    
    async def _process_event(self, event: dict):
        """Process single event through OODA loop."""
        print(f"\n📨 Event: {event['type']}")
        
        # 2. ORIENT
        situation = self._orient(event)
        print(f"   Complexity: {situation['complexity']}, Urgency: {situation['urgency']}")
        
        # 3. DECIDE (Route)
        building_name = self.router.route(
            event['type'], 
            event['data'], 
            situation
        )
        print(f"   → Routing to: {building_name}")
        
        # 4. ACT
        result = await self._act(building_name, event, situation)
        self.stats["actions"] += 1
        
        # 5. LEARN
        self._learn(event, building_name, result)
        
        # Update context
        self.context.last_building = building_name
    
    # ═══════════════════════════════════════════════════════════
    # PERCEIVE
    # ═══════════════════════════════════════════════════════════
    
    async def _perceive(self) -> list[dict]:
        """Gather all inputs."""
        events = []
        
        # Check for user input (stdin/file/socket)
        events.extend(await self._check_user_input())
        
        # Check Control Tower directives
        if hasattr(self.city, 'control_tower'):
            directives = self._get_active_directives()
            for d in directives:
                events.append({"type": "directive", "data": d})
        
        # Check Notifications
        if hasattr(self.city, 'notifications'):
            alerts = self._get_pending_alerts()
            for a in alerts:
                events.append({"type": "alert", "data": a})
        
        return events
    
    async def _check_user_input(self) -> list[dict]:
        """Check for user messages."""
        # TODO: Implement actual input checking
        # For now, check a file for commands
        cmd_file = Path.home() / ".paradise-city" / "mayor-command.txt"
        if cmd_file.exists():
            text = cmd_file.read_text().strip()
            cmd_file.unlink()  # Clear after reading
            return [{"type": "message", "data": {"text": text, "source": "mayor"}}]
        return []
    
    def _get_active_directives(self) -> list[dict]:
        """Get pending directives from Control Tower."""
        try:
            if hasattr(self.city.control_tower, 'get_active'):
                return self.city.control_tower.get_active()
        except Exception:
            pass
        return []
    
    def _get_pending_alerts(self) -> list[dict]:
        """Get pending alerts from Notifications."""
        try:
            if hasattr(self.city.notifications, 'get_pending'):
                return self.city.notifications.get_pending()
        except Exception:
            pass
        return []
    
    # ═══════════════════════════════════════════════════════════
    # ORIENT
    # ═══════════════════════════════════════════════════════════
    
    def _orient(self, event: dict) -> dict:
        """Analyze event."""
        data = event.get("data", {})
        text = str(data.get("text", ""))
        
        # Simple heuristics
        complexity = min(10, len(text) / 50)  # Longer = more complex
        urgency = 5  # Default
        
        # Check for urgency keywords
        urgent_words = ["urgent", "critical", "asap", "now", "broken", "error", "fix"]
        if any(w in text.lower() for w in urgent_words):
            urgency = 9
        
        return {
            "complexity": round(complexity),
            "urgency": urgency,
            "text": text,
            "timestamp": datetime.now().isoformat(),
        }
    
    # ═══════════════════════════════════════════════════════════
    # ACT
    # ═══════════════════════════════════════════════════════════
    
    async def _act(self, building_name: str, event: dict, situation: dict) -> dict:
        """Execute through building."""
        
        building = self.router.buildings.get(building_name)
        if not building:
            return {"success": False, "error": f"Unknown building: {building_name}"}
        
        try:
            # Route to building-specific handler
            handlers = {
                "factory": self._act_factory,
                "library": self._act_library,
                "museum": self._act_museum,
                "test_track": self._act_test_track,
                "repair_shop": self._act_repair_shop,
                "immigration": self._act_immigration,
                "control_tower": self._act_control_tower,
                "port": self._act_port,
                "notifications": self._act_notifications,
            }
            
            handler = handlers.get(building_name, self._act_default)
            return await handler(building, event, situation)
            
        except Exception as e:
            print(f"   ❌ Action failed: {e}")
            return {"success": False, "error": str(e)}
    
    async def _act_factory(self, building, event: dict, situation: dict) -> dict:
        """Execute through Factory - create and execute ticket."""
        print("   🏭 Factory creating ticket...")
        try:
            # Import Factory orchestrator
            from factory.orchestrator import Orchestrator, Ticket, Priority
            
            orch = Orchestrator()
            
            # Create ticket from event
            ticket_data = {
                "description": event.get("data", {}).get("text", "Unknown task"),
                "complexity": situation.get("complexity", 5),
                "priority": Priority.HIGH if situation.get("urgency", 5) > 7 else Priority.NORMAL,
            }
            
            ticket = orch.create_ticket(**ticket_data)
            print(f"      Ticket {ticket.id} created")
            
            # Execute ticket
            result = orch.execute_ticket(ticket.id)
            
            return {
                "success": result.success,
                "building": "factory",
                "ticket_id": ticket.id,
                "result": result.output if result.success else result.error,
            }
        except Exception as e:
            print(f"      Factory error: {e}")
            return {"success": False, "building": "factory", "error": str(e)}
    
    async def _act_library(self, building, event: dict, situation: dict) -> dict:
        """Execute through Library - research query."""
        print("   📚 Library researching...")
        try:
            from library.research import ResearchEngine, ResearchQuery
            
            engine = ResearchEngine()
            
            # Extract query from event
            query_text = event.get("data", {}).get("text", "")
            # Remove common prefixes
            for prefix in ["research", "find", "lookup", "search"]:
                if query_text.lower().startswith(prefix):
                    query_text = query_text[len(prefix):].strip()
                    break
            
            query = ResearchQuery(query=query_text, max_results=5)
            
            print(f"      Query: {query_text[:50]}...")
            result = await engine.research(query)
            
            # Store in working memory
            self.context.working_memory[f"research_{datetime.now().timestamp()}"] = {
                "query": query_text,
                "results": len(result.results),
            }
            
            return {
                "success": True,
                "building": "library",
                "results_count": len(result.results),
                "citations": [c.source for c in result.citations[:3]],
            }
        except Exception as e:
            print(f"      Library error: {e}")
            return {"success": False, "building": "library", "error": str(e)}
    
    async def _act_museum(self, building, event: dict, situation: dict) -> dict:
        """Execute through Museum - visualize/map."""
        print("   🗺️ Museum visualizing...")
        try:
            from museum.guide import MuseumGuide
            from museum.cartographers import get_cartographer
            
            guide = MuseumGuide()
            
            # Determine what to visualize
            text = event.get("data", {}).get("text", "")
            
            # Find relevant maps
            maps = guide.find_maps(query=text, limit=3)
            
            if maps:
                print(f"      Found {len(maps)} relevant maps")
                return {
                    "success": True,
                    "building": "museum",
                    "maps_found": len(maps),
                    "map_names": [m.name for m in maps],
                }
            else:
                return {
                    "success": True,
                    "building": "museum",
                    "message": "No relevant maps found",
                }
        except Exception as e:
            print(f"      Museum error: {e}")
            return {"success": False, "building": "museum", "error": str(e)}
    
    async def _act_test_track(self, building, event: dict, situation: dict) -> dict:
        """Execute through Test Track - run tests."""
        print("   🧪 Test Track verifying...")
        try:
            from testtrack.core import TestRunner
            
            runner = TestRunner()
            
            # Run tests based on event
            text = event.get("data", {}).get("text", "")
            
            # Auto-detect test targets
            if ".py" in text or "test" in text.lower():
                print("      Running Python tests...")
                result = runner.run_tests(pattern="test_*.py")
            else:
                result = runner.run_all()
            
            return {
                "success": result.passed,
                "building": "test_track",
                "tests_run": result.tests_run,
                "passed": result.passed_count,
                "failed": result.failed_count,
            }
        except Exception as e:
            print(f"      Test Track error: {e}")
            return {"success": False, "building": "test_track", "error": str(e)}
    
    async def _act_repair_shop(self, building, event: dict, situation: dict) -> dict:
        """Execute through Repair Shop - debug/fix."""
        print("   🔧 Repair Shop fixing...")
        try:
            from repairshop.core import RepairShop, DebugSession
            
            shop = RepairShop()
            
            # Create debug session
            text = event.get("data", {}).get("text", "")
            session = shop.create_session(
                description=text,
                error_context=event.get("data", {}),
            )
            
            print(f"      Debug session {session.id} created")
            
            # Run diagnostics
            diagnosis = shop.diagnose(session.id)
            
            return {
                "success": True,
                "building": "repair_shop",
                "session_id": session.id,
                "diagnosis": diagnosis.summary,
                "suggested_fixes": diagnosis.fixes,
            }
        except Exception as e:
            print(f"      Repair Shop error: {e}")
            return {"success": False, "building": "repair_shop", "error": str(e)}
    
    async def _act_immigration(self, building, event: dict, situation: dict) -> dict:
        """Execute through Immigration (swarm)."""
        print("   🐝 Immigration spawning swarm...")
        try:
            from immigration.swarm_engine import SwarmEngine, TaskDecomposer
            from immigration.spawn_interface import SpawnInterface
            
            # Decompose task into sub-tasks
            text = event.get("data", {}).get("text", "")
            decomposer = TaskDecomposer()
            subtasks = decomposer.decompose(text, max_subtasks=5)
            
            print(f"      Decomposed into {len(subtasks)} subtasks")
            
            # Spawn swarm
            swarm = SwarmEngine()
            swarm_id = swarm.spawn(subtasks)
            
            print(f"      Swarm {swarm_id} active")
            
            # Wait for completion (with timeout)
            results = await swarm.wait_for_completion(swarm_id, timeout=300)
            
            return {
                "success": True,
                "building": "immigration",
                "swarm_id": swarm_id,
                "subtasks": len(subtasks),
                "completed": sum(1 for r in results if r.success),
                "failed": sum(1 for r in results if not r.success),
            }
        except Exception as e:
            print(f"      Immigration error: {e}")
            return {"success": False, "building": "immigration", "error": str(e)}
    
    async def _act_control_tower(self, building, event: dict, situation: dict) -> dict:
        """Execute through Control Tower - planning/directives."""
        print("   🗼 Control Tower planning...")
        try:
            from controltower.directives import DirectiveIssuer
            
            issuer = DirectiveIssuer()
            
            # Create strategic directive
            text = event.get("data", {}).get("text", "")
            
            directive = issuer.issue(
                text=text,
                priority="high" if situation.get("urgency", 5) > 7 else "normal",
                source="gus_runtime",
                complexity=situation.get("complexity", 5),
            )
            
            print(f"      Directive {directive.id} issued")
            
            # Get plan
            plan = issuer.create_plan(directive.id)
            
            return {
                "success": True,
                "building": "control_tower",
                "directive_id": directive.id,
                "plan_steps": len(plan.steps) if plan else 0,
                "estimated_duration": plan.estimated_duration if plan else None,
            }
        except Exception as e:
            print(f"      Control Tower error: {e}")
            return {"success": False, "building": "control_tower", "error": str(e)}
    
    async def _act_port(self, building, event: dict, situation: dict) -> dict:
        """Execute through Port - MAYOR USES CLAUDE OPUS ONLY."""
        print("   ⚓ Port querying (MAYOR - CLAUDE OPUS)...")
        try:
            # MAYOR IS LOCKED TO CLAUDE OPUS
            # For high-quality operational decision-making
            import anthropic
            
            client = anthropic.Anthropic(
                api_key=os.environ.get("ANTHROPIC_API_KEY")
            )
            
            text = event.get("data", {}).get("text", "")
            
            # Use Claude Opus for all Mayor decisions
            response = client.messages.create(
                model="claude-3-opus-20240229",
                max_tokens=1024,
                messages=[{"role": "user", "content": text}]
            )
            
            content = response.content[0].text if response.content else ""
            
            # Track cost in Governor
            if hasattr(self.city, 'governor'):
                self.city.governor.record_spend(
                    amount=response.usage.input_tokens * 0.000015 + 
                           response.usage.output_tokens * 0.000075,
                    category="mayor_opus",
                    description="Mayor operational decision"
                )
            
            return {
                "success": True,
                "building": "port",
                "model_used": "claude-3-opus-20240229",
                "cost": f"${(response.usage.input_tokens * 0.000015 + response.usage.output_tokens * 0.000075):.4f}",
                "response_preview": content[:100] + "..." if len(content) > 100 else content,
            }
        except Exception as e:
            print(f"      Port error: {e}")
            # Fallback to ollama if Opus fails
            return await self._act_port_fallback(building, event, situation)
    
    async def _act_port_fallback(self, building, event: dict, situation: dict) -> dict:
        """Fallback to Ollama if Claude Opus unavailable."""
        print("   ⚓ Port fallback to Ollama...")
        try:
            import requests
            
            text = event.get("data", {}).get("text", "")
            
            response = requests.post(
                "http://localhost:11434/api/generate",
                json={
                    "model": "llama3.2:3b",
                    "prompt": text,
                    "stream": False
                },
                timeout=60
            )
            
            if response.ok:
                result = response.json()
                content = result.get("response", "")
                
                return {
                    "success": True,
                    "building": "port",
                    "model_used": "llama3.2:3b (FALLBACK)",
                    "response_preview": content[:100] + "..." if len(content) > 100 else content,
                    "note": "Claude Opus failed - using Ollama fallback"
                }
            else:
                raise Exception(f"Ollama error: {response.status_code}")
                
        except Exception as e2:
            return {
                "success": False,
                "building": "port",
                "error": f"Opus failed: {e}, Fallback failed: {e2}"
            }
    
    async def _act_notifications(self, building, event: dict, situation: dict) -> dict:
        """Execute through Notifications - send alerts."""
        print("   🔔 Notifications sending...")
        try:
            from notifications.center import NotificationCenter, AlertSeverity
            
            center = NotificationCenter()
            
            # Send notification
            data = event.get("data", {})
            
            severity = AlertSeverity.INFO
            if "error" in str(data).lower() or "failed" in str(data).lower():
                severity = AlertSeverity.ERROR
            elif "warning" in str(data).lower():
                severity = AlertSeverity.WARNING
            
            result = center.send_alert(
                title=data.get("title", "Gus Runtime Notification"),
                message=data.get("text", str(data)),
                severity=severity,
                building="gus_runtime",
            )
            
            return {
                "success": result.delivered,
                "building": "notifications",
                "channels": result.channels_used,
                "recipients": result.recipient_count,
            }
        except Exception as e:
            print(f"      Notifications error: {e}")
            return {"success": False, "building": "notifications", "error": str(e)}
    
    async def _act_default(self, building, event: dict, situation: dict) -> dict:
        """Default action."""
        return {"success": False, "error": "No handler implemented"}
    
    # ═══════════════════════════════════════════════════════════
    # LEARN
    # ═══════════════════════════════════════════════════════════
    
    def _learn(self, event: dict, building: str, result: dict):
        """Update from experience."""
        success = result.get("success", False)
        
        # Store in working memory
        key = f"{event['type']}_{building}"
        self.context.working_memory[key] = {
            "success": success,
            "timestamp": datetime.now().isoformat(),
        }
        
        # Log to history
        with open(self.checkpoint.history_file, 'a') as f:
            f.write(json.dumps({
                "timestamp": datetime.now().isoformat(),
                "event_type": event['type'],
                "building": building,
                "success": success,
            }) + "\n")
    
    # ═══════════════════════════════════════════════════════════
    # STATE MANAGEMENT
    # ═══════════════════════════════════════════════════════════
    
    def _checkpoint(self):
        """Save state."""
        self.checkpoint.save(self.context)
        print(f"💾 Checkpoint saved")
    
    # ═══════════════════════════════════════════════════════════
    # MAYOR INTERFACE
    # ═══════════════════════════════════════════════════════════
    
    def get_status(self) -> dict:
        """Current status for Mayor."""
        return {
            "running": self.running,
            "session_id": self.context.session_id,
            "active_directives": len(self.context.active_directives),
            "last_building": self.context.last_building,
            "pending_decisions": len(self.context.pending_decisions),
            "stats": self.stats,
            "buildings": list(self.router.buildings.keys()),
        }
    
    def issue_directive(self, text: str, priority: str = "normal") -> dict:
        """Mayor issues directive."""
        directive = {
            "id": f"DIR-{uuid.uuid4().hex[:6].upper()}",
            "text": text,
            "priority": priority,
            "source": "mayor",
            "created": datetime.now().isoformat(),
        }
        
        self.context.active_directives.append(directive["id"])
        
        # Add to event queue (works with or without running loop)
        try:
            loop = asyncio.get_running_loop()
            asyncio.create_task(self.event_queue.put({
                "type": "directive",
                "data": directive,
            }))
        except RuntimeError:
            # No loop running - queue it for later
            pass
        
        return directive
    
    def pause(self):
        """Pause the loop."""
        self.running = False
        self._checkpoint()
        print("⏸️ Runtime paused")
    
    def resume(self):
        """Resume the loop."""
        self.running = True
        print("▶️ Runtime resumed")


# ═══════════════════════════════════════════════════════════════════
# CLI ENTRY POINT
# ═════════════════════════════════════════════════════════════════==

def main():
    """CLI entry point."""
    runtime = GusRuntime()
    
    if len(sys.argv) > 1:
        command = sys.argv[1]
        
        if command == "status":
            print(json.dumps(runtime.get_status(), indent=2))
            
        elif command == "directive":
            text = " ".join(sys.argv[2:])
            result = runtime.issue_directive(text)
            print(f"📋 Directive issued: {result['id']}")
            
        elif command == "run":
            try:
                asyncio.run(runtime.run())
            except KeyboardInterrupt:
                runtime.pause()
                print("\n👋 Goodbye!")
                
        elif command == "test":
            # Quick test - issue a directive and run one loop
            runtime.issue_directive("Test the runtime system", "low")
            
            async def test_loop():
                runtime.running = True
                events = await runtime._perceive()
                for event in events:
                    await runtime._process_event(event)
                runtime._checkpoint()
            
            asyncio.run(test_loop())
            print("\n✅ Test complete!")
            print(json.dumps(runtime.get_status(), indent=2))
            
        else:
            print(f"Unknown command: {command}")
            print("Usage: python runtime.py [status|directive <text>|run|test]")
    else:
        print("Gus Runtime - Paradise City v4")
        print("=" * 40)
        print("Commands:")
        print("  python gus/runtime.py status")
        print("  python gus/runtime.py directive 'Research auth best practices'")
        print("  python gus/runtime.py run")
        print("  python gus/runtime.py test")


if __name__ == "__main__":
    main()
