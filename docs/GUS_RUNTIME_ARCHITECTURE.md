# Paradise City v4: The Gus Runtime Architecture

## Core Principle: One Brain, Many Hands

Instead of scattered files, **one orchestrator** (`gus/runtime.py`) coordinates all buildings through a unified event loop. Everything else is plugins.

```
┌─────────────────────────────────────────────────────────────┐
│                      GUS RUNTIME                            │
│                    (Single Entry Point)                     │
├─────────────────────────────────────────────────────────────┤
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐     │
│  │ Event Loop   │  │ State Keeper │  │ Router       │     │
│  │ (perceive)   │  │ (checkpoint) │  │ (orient)     │     │
│  └──────────────┘  └──────────────┘  └──────────────┘     │
├─────────────────────────────────────────────────────────────┤
│                    Building Interface                       │
│         (All buildings expose: can_do(), do(), status())   │
├─────────────────────────────────────────────────────────────┤
│  Control  │   Port    │  Factory  │ Library │ Museum │ ... │
│  Tower    │ (LLM)     │ (Tasks)   │(Research│(Maps)  │     │
└─────────────────────────────────────────────────────────────┘
```

---

## 1. AGENT LOOP → `gus/runtime.py` (One File)

**Not scattered across buildings. One event loop that uses buildings.**

```python
#!/usr/bin/env python3
"""Gus Runtime - My operational consciousness.

One process, one loop, all buildings as plugins.
"""
import asyncio
from dataclasses import dataclass
from datetime import datetime
from typing import Callable

from paradise import ParadiseCity  # All buildings accessible

@dataclass
class Context:
    """My current operational state (checkpointed to disk)."""
    session_id: str
    user_id: str
    active_directives: list[str]
    working_memory: dict  # What I'm currently holding
    last_building: str    # Where I was
    pending_decisions: list[dict]

class GusRuntime:
    """My brain. One class, one loop, uses all buildings."""
    
    def __init__(self):
        self.city = ParadiseCity()  # All buildings
        self.context = self._load_checkpoint()
        self.running = False
        
    # ═══════════════════════════════════════════════════════════
    # THE LOOP (One method, runs forever)
    # ═══════════════════════════════════════════════════════════
    
    async def run(self):
        """Main loop: perceive → orient → decide → act → learn."""
        self.running = True
        
        while self.running:
            # 1. PERCEIVE: What's new?
            events = await self._perceive()
            
            for event in events:
                # 2. ORIENT: What does this mean?
                situation = self._orient(event)
                
                # 3. DECIDE: Route to building
                building = self._route(situation)
                
                # 4. ACT: Execute
                result = await self._act(building, situation)
                
                # 5. LEARN: Update trust/memory
                self._learn(event, building, result)
                
                # Checkpoint state
                self._checkpoint()
            
            await asyncio.sleep(1)  # Don't spin
    
    # ═══════════════════════════════════════════════════════════
    # PERCEIVE (Input gathering - all sources)
    # ═══════════════════════════════════════════════════════════
    
    async def _perceive(self) -> list[dict]:
        """Gather all inputs: messages, files, cron, directives."""
        events = []
        
        # Check Postal (new messages)
        if inbox := self.city.postal.check_inbox():
            events.append({"type": "message", "data": inbox})
        
        # Check Notifications (alerts)
        if alerts := self.city.notifications.get_pending():
            events.extend([{"type": "alert", "data": a} for a in alerts])
        
        # Check Control Tower (new directives)
        if directives := self.city.control_tower.get_active():
            events.extend([{"type": "directive", "data": d} for d in directives])
        
        # Check file system (workspace changes)
        if changes := self._detect_file_changes():
            events.append({"type": "files_changed", "data": changes})
        
        # Check prospective memory (reminders)
        if reminders := self.city.memory.get_reminders():
            events.extend([{"type": "reminder", "data": r} for r in reminders])
        
        return events
    
    # ═══════════════════════════════════════════════════════════
    # ORIENT (Situation analysis)
    # ═══════════════════════════════════════════════════════════
    
    def _orient(self, event: dict) -> dict:
        """Analyze event through Governor lens."""
        analysis = {
            "event": event,
            "urgency": self._score_urgency(event),
            "complexity": self._score_complexity(event),
            "sensitivity": self._check_sensitivity(event),
            "cost_estimate": self._estimate_cost(event),
            "context": self._retrieve_context(event),
        }
        
        # Museum: Get relevant maps
        if event["type"] == "code_task":
            analysis["relevant_maps"] = self.city.museum.find_maps(event["data"])
        
        return analysis
    
    # ═══════════════════════════════════════════════════════════
    # ROUTE (Building selection - THE BRAIN)
    # ═══════════════════════════════════════════════════════════
    
    def _route(self, situation: dict) -> str:
        """Decide which building handles this."""
        event_type = situation["event"]["type"]
        complexity = situation["complexity"]
        
        # Simple routing matrix
        routes = {
            # Event Type → Building
            "message": self._route_message,
            "directive": self._route_directive,
            "alert": self._route_alert,
            "files_changed": self._route_file_change,
            "reminder": self._route_reminder,
        }
        
        router = routes.get(event_type, self._route_default)
        return router(situation)
    
    def _route_directive(self, situation: dict) -> str:
        """Route directives based on type."""
        directive = situation["event"]["data"]
        
        if "test" in directive.lower():
            return "test_track"
        elif "research" in directive.lower() or "find" in directive.lower():
            return "library"
        elif "visualize" in directive.lower() or "map" in directive.lower():
            return "museum"
        elif "deploy" in directive.lower() or "build" in directive.lower():
            return "factory"
        elif "fix" in directive.lower() or "debug" in directive.lower():
            return "repair_shop"
        else:
            # Complex tasks → Immigration (swarm)
            if situation["complexity"] > 7:
                return "immigration"
            return "factory"
    
    def _route_message(self, situation: dict) -> str:
        """Route user messages."""
        msg = situation["event"]["data"]
        
        # Simple Q&A → Port (quick LLM)
        if self._is_simple_question(msg):
            return "port"
        
        # Complex request → Control Tower (planning)
        if situation["complexity"] > 5:
            return "control_tower"
        
        # Code work → Factory
        return "factory"
    
    # ═══════════════════════════════════════════════════════════
    # ACT (Execution through buildings)
    # ═══════════════════════════════════════════════════════════
    
    async def _act(self, building: str, situation: dict) -> dict:
        """Execute through selected building."""
        
        buildings = {
            "port": self._act_port,
            "factory": self._act_factory,
            "library": self._act_library,
            "museum": self._act_museum,
            "test_track": self._act_test_track,
            "repair_shop": self._act_repair_shop,
            "immigration": self._act_immigration,
            "control_tower": self._act_control_tower,
        }
        
        handler = buildings.get(building, self._act_default)
        
        # Update context
        self.context.last_building = building
        
        # Execute
        return await handler(situation)
    
    async def _act_immigration(self, situation: dict) -> dict:
        """Spawn parallel sub-agents for complex tasks."""
        tasks = self._decompose_task(situation)
        
        # Spawn swarm
        swarm = self.city.immigration.spawn_swarm(
            tasks=tasks,
            coordination="parallel",  # or "sequential", "hierarchical"
        )
        
        # Monitor progress
        results = await swarm.wait_for_completion()
        
        # Synthesize results
        return self._synthesize_results(results)
    
    async def _act_factory(self, situation: dict) -> dict:
        """Queue task through Factory daemon."""
        ticket = self.city.factory.create_ticket(
            task=situation["event"]["data"],
            priority=situation["urgency"],
            context=situation["context"],
        )
        
        # Wait for completion (or return immediately for async)
        return await self.city.factory.execute_ticket(ticket)
    
    # ═══════════════════════════════════════════════════════════
    # LEARN (Feedback loop)
    # ═══════════════════════════════════════════════════════════
    
    def _learn(self, event: dict, building: str, result: dict):
        """Update trust scores and patterns."""
        
        # Update building trust
        success = result.get("success", False)
        self.city.control_tower.update_trust(building, success)
        
        # Store pattern
        self.city.memory.store_experience({
            "event_type": event["type"],
            "building_used": building,
            "success": success,
            "timestamp": datetime.now().isoformat(),
        })
        
        # Update routing heuristics
        if not success:
            self._update_fallback_routes(event, building)
    
    # ═══════════════════════════════════════════════════════════
    # STATE MANAGEMENT (Session Bridge)
    # ═══════════════════════════════════════════════════════════
    
    def _checkpoint(self):
        """Save state to disk (survives restarts)."""
        checkpoint = {
            "session_id": self.context.session_id,
            "timestamp": datetime.now().isoformat(),
            "active_directives": self.context.active_directives,
            "working_memory": self.context.working_memory,
            "last_building": self.context.last_building,
            "pending_decisions": self.context.pending_decisions,
        }
        
        # Save to Memory v2 (FSRS-6)
        self.city.memory.checkpoint_state(checkpoint)
    
    def _load_checkpoint(self) -> Context:
        """Restore state from disk."""
        checkpoint = self.city.memory.load_checkpoint()
        
        return Context(
            session_id=checkpoint.get("session_id", self._generate_id()),
            user_id=checkpoint.get("user_id", "unknown"),
            active_directives=checkpoint.get("active_directives", []),
            working_memory=checkpoint.get("working_memory", {}),
            last_building=checkpoint.get("last_building", ""),
            pending_decisions=checkpoint.get("pending_decisions", []),
        )
    
    # ═══════════════════════════════════════════════════════════
    # MAYOR INTERFACE (Control/Visibility)
    # ═══════════════════════════════════════════════════════════
    
    def get_status(self) -> dict:
        """Current state for Mayor dashboard."""
        return {
            "running": self.running,
            "session_id": self.context.session_id,
            "active_directives": len(self.context.active_directives),
            "last_building": self.context.last_building,
            "building_health": self._get_building_health(),
            "recent_events": self._get_recent_events(10),
            "pending_decisions": self.context.pending_decisions,
        }
    
    def pause(self):
        """Pause the loop (awaiting Mayor input)."""
        self.running = False
        self._checkpoint()
    
    def resume(self):
        """Resume the loop."""
        self.running = True
    
    def issue_directive(self, directive: str, priority: str = "normal"):
        """Mayor issues directive directly."""
        return self.city.control_tower.issue_directive(
            text=directive,
            priority=priority,
            source="mayor",
        )


# ═══════════════════════════════════════════════════════════════════
# ENTRY POINT
# ═════════════════════════════════════════════════════════════════==

if __name__ == "__main__":
    runtime = GusRuntime()
    
    # CLI modes
    import sys
    
    if len(sys.argv) > 1:
        if sys.argv[1] == "status":
            import json
            print(json.dumps(runtime.get_status(), indent=2))
        elif sys.argv[1] == "directive":
            runtime.issue_directive(" ".join(sys.argv[2:]))
        elif sys.argv[1] == "run":
            asyncio.run(runtime.run())
    else:
        # Default: start the loop
        print("Starting Gus Runtime...")
        asyncio.run(runtime.run())
```

---

## 2. Building Router Logic

**Not a separate file. Embedded in `_route()` method above.**

But buildings expose consistent interface:

```python
# Each building implements:
class Building:
    def can_do(self, task: dict) -> tuple[bool, float]:  # (yes/no, confidence)
        """Can this building handle this task?"""
        
    def do(self, task: dict) -> dict:
        """Execute the task."""
        
    def status(self) -> dict:
        """Current load/health."""
```

---

## 3. Session Bridge

**State lives in ONE place: `~/.paradise-city/gus-state.jsonl`**

```
~/.paradise-city/
├── gus-state.jsonl          # My checkpoint (single file)
├── directives-active/       # Control Tower
├── memory-v2/               # FSRS-6
└── ... (existing)
```

The runtime checkpoints every loop iteration. On restart, I resume exactly where I left off.

---

## 4. Mayor Dashboard

**`paradise.py` enhanced with `--mayor` flag:**

```bash
# See my brain
python paradise.py --mayor status

# Visual dashboard
python paradise.py --mayor dashboard  # Opens web UI

# Issue directive
python paradise.py --mayor directive "Fix the auth bug"

# See what I'm doing
python paradise.py --mayor watch  # Live feed
```

---

## File Count: Minimal

| Component | Files |
|-----------|-------|
| Gus Runtime | `gus/runtime.py` (1 file, ~400 lines) |
| Building Interface | Each building adds 1 method to `runtime.py` |
| State | `~/.paradise-city/gus-state.jsonl` (1 file) |
| Mayor Dashboard | `paradise.py --mayor` (adds to existing) |

**Total new files: 2** (`gus/runtime.py`, state file)

---

## How It Works in Practice

```
You: "Research the best way to handle auth"
     ↓
Runtime.perceive() → message event
     ↓
Runtime.orient() → complexity=6, sensitivity=high
     ↓
Runtime.route() → "library" (research task)
     ↓
Runtime.act() → Library.do(research)
     ↓
Runtime.learn() → Library trust ↑
     ↓
Runtime.checkpoint() → state saved
     ↓
Me: "Here's what I found..."
```

For parallel work:
```
You: "Fix all the bugs in these 5 files"
     ↓
Runtime.route() → complexity=8 → "immigration"
     ↓
Runtime.act() → spawn 5 parallel agents
     ↓
Synthesize → present unified results
```

---

## Next Steps

1. **Create `gus/runtime.py`** - The core loop
2. **Add checkpoint methods to Memory v2** - State persistence
3. **Extend `paradise.py --mayor`** - Dashboard
4. **Wire up each building** - One at a time

Want me to start building this? I can create the runtime first, then we test it, then add buildings incrementally.