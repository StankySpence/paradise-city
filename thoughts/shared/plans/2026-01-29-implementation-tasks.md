# Implementation Tasks - M4 Mini Architecture

**Created:** 2026-01-29
**Status:** Ready for Review
**Estimated Duration:** 7 days

---

## Sprint Overview

| Sprint | Focus | Duration | Dependencies |
|--------|-------|----------|--------------|
| 1 | MLX Adapter | 1 day | None |
| 2 | Postal Receive Endpoint | 0.5 day | None |
| 3 | Grok Adapter | 1 day | None |
| 4 | Port MLX Integration | 0.5 day | Sprint 1 |
| 5 | Moltbot Skills | 1 day | Sprint 2 |
| 6 | Finance Sentinel Migration | 1 day | Sprint 3 |
| 7 | Mini Deployment | 1 day | All |
| 8 | Testing & Validation | 1 day | Sprint 7 |

---

## Sprint 1: MLX Adapter

**Goal:** Create Embassy adapter for MLX inference.

### Task 1.1: Create MLX Adapter Skeleton

**File:** `embassy/mlx/adapter.py`

```python
"""
MLX Embassy Adapter

Apple Silicon native inference using MLX-LM.
Target: 230+ tokens/sec on M4.
"""

from pathlib import Path
from typing import Optional, AsyncIterator
import json

# MLX imports (will fail gracefully if not installed)
try:
    import mlx_lm
    MLX_AVAILABLE = True
except ImportError:
    MLX_AVAILABLE = False

from ..base import (
    EmbassyAdapter,
    ExecutionRequest,
    ExecutionResponse,
    Capabilities,
    Message,
)


class MLXAdapter(EmbassyAdapter):
    """MLX-native adapter for Apple Silicon inference."""

    name = "mlx"
    provider = "mlx"

    # Model mapping: tier -> MLX model path
    MODEL_MAP = {
        "fast": "mlx-community/Llama-3.2-3B-Instruct-4bit",
        "balanced": "mlx-community/Llama-3.1-8B-Instruct-4bit",
        "powerful": "mlx-community/Nemotron-Nano-8B-4bit",
        "code": "mlx-community/CodeLlama-7b-Instruct-4bit",
    }

    def __init__(self, model_path: Optional[str] = None):
        self.model_path = model_path
        self._model = None
        self._tokenizer = None

    @property
    def available(self) -> bool:
        return MLX_AVAILABLE

    def capabilities(self) -> Capabilities:
        return Capabilities(
            streaming=True,
            function_calling=False,  # Not supported by base MLX-LM
            vision=False,
            max_tokens=8192,
            context_window=128000,
        )

    async def load_model(self, tier: str = "balanced"):
        """Load model for specified tier."""
        if not MLX_AVAILABLE:
            raise RuntimeError("MLX not available. Install with: pip install mlx-lm")

        model_name = self.MODEL_MAP.get(tier, self.MODEL_MAP["balanced"])

        # Use cached model if same
        if self._model and self.model_path == model_name:
            return

        self._model, self._tokenizer = mlx_lm.load(model_name)
        self.model_path = model_name

    async def execute(self, request: ExecutionRequest) -> ExecutionResponse:
        """Execute inference request."""
        tier = request.metadata.get("tier", "balanced")
        await self.load_model(tier)

        # Format messages for chat
        prompt = self._format_messages(request.messages)

        # Generate
        response = mlx_lm.generate(
            self._model,
            self._tokenizer,
            prompt=prompt,
            max_tokens=request.max_tokens or 2048,
            temp=request.temperature or 0.7,
        )

        return ExecutionResponse(
            content=response,
            model=self.model_path,
            usage={
                "prompt_tokens": len(self._tokenizer.encode(prompt)),
                "completion_tokens": len(self._tokenizer.encode(response)),
            },
        )

    async def stream(self, request: ExecutionRequest) -> AsyncIterator[str]:
        """Stream inference response."""
        tier = request.metadata.get("tier", "balanced")
        await self.load_model(tier)

        prompt = self._format_messages(request.messages)

        for token in mlx_lm.stream_generate(
            self._model,
            self._tokenizer,
            prompt=prompt,
            max_tokens=request.max_tokens or 2048,
            temp=request.temperature or 0.7,
        ):
            yield token

    def _format_messages(self, messages: list[Message]) -> str:
        """Format messages for Llama-style chat."""
        formatted = []
        for msg in messages:
            role = msg.role
            content = msg.content

            if role == "system":
                formatted.append(f"<|system|>\n{content}</s>")
            elif role == "user":
                formatted.append(f"<|user|>\n{content}</s>")
            elif role == "assistant":
                formatted.append(f"<|assistant|>\n{content}</s>")

        # Add assistant prompt
        formatted.append("<|assistant|>\n")

        return "\n".join(formatted)

    async def health_check(self) -> bool:
        """Check if MLX is available and working."""
        if not MLX_AVAILABLE:
            return False

        try:
            # Quick test load
            await self.load_model("fast")
            return True
        except Exception:
            return False
```

**Validation:**
```bash
python -c "from embassy.mlx.adapter import MLXAdapter; print(MLXAdapter().available)"
```

### Task 1.2: Create `__init__.py`

**File:** `embassy/mlx/__init__.py`

```python
"""MLX Embassy Adapter."""
from .adapter import MLXAdapter

__all__ = ["MLXAdapter"]
```

### Task 1.3: Register Adapter

**File:** `embassy/__init__.py` (modify)

Add to imports:
```python
from .mlx import MLXAdapter
```

Add to `ADAPTERS` dict:
```python
ADAPTERS = {
    # ... existing adapters
    "mlx": MLXAdapter,
}
```

---

## Sprint 2: Postal Receive Endpoint

**Goal:** Create CLI endpoint for Moltbot to send messages to Paradise City.

### Task 2.1: Create Receive CLI

**File:** `postal/receive.py`

```python
#!/usr/bin/env python3
"""
Postal Receive Endpoint

CLI endpoint for external systems (Moltbot) to send handoffs to Paradise City.

Usage:
    python -m postal.receive < handoff.json
    echo '{"source": "moltbot", "payload": {...}}' | python -m postal.receive
"""

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from core.schemas import validate_handoff
from core.security import validate_json, sanitize_input


INBOX_PATH = Path.home() / ".autonomous" / "paradise-city" / "postal" / "inbox"
TRACKING_PATH = Path.home() / ".autonomous" / "paradise-city" / "postal" / "tracking"


def generate_handoff_id() -> str:
    """Generate unique handoff ID."""
    ts = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    return f"H-{ts}"


def receive_handoff(data: dict) -> dict:
    """Process incoming handoff."""
    # Validate schema
    validated = validate_handoff(data)

    # Generate ID if not provided
    handoff_id = validated.get("handoff_id") or generate_handoff_id()
    validated["handoff_id"] = handoff_id

    # Add metadata
    validated["received_at"] = datetime.now(timezone.utc).isoformat()
    validated["status"] = "received"

    # Ensure inbox exists
    INBOX_PATH.mkdir(parents=True, exist_ok=True)
    TRACKING_PATH.mkdir(parents=True, exist_ok=True)

    # Write to inbox
    inbox_file = INBOX_PATH / f"{handoff_id}.json"
    inbox_file.write_text(json.dumps(validated, indent=2))

    # Write tracking record
    tracking = {
        "handoff_id": handoff_id,
        "source": validated.get("source", "unknown"),
        "destination": validated.get("destination", "controltower"),
        "status": "received",
        "received_at": validated["received_at"],
        "history": [
            {"status": "received", "timestamp": validated["received_at"]}
        ]
    }
    tracking_file = TRACKING_PATH / f"{handoff_id}.json"
    tracking_file.write_text(json.dumps(tracking, indent=2))

    return {
        "success": True,
        "handoff_id": handoff_id,
        "message": f"Handoff received and queued: {inbox_file}",
    }


def main():
    parser = argparse.ArgumentParser(description="Postal Receive Endpoint")
    parser.add_argument(
        "--file", "-f",
        type=str,
        help="Read handoff from file instead of stdin"
    )
    parser.add_argument(
        "--validate-only",
        action="store_true",
        help="Validate without processing"
    )

    args = parser.parse_args()

    # Read input
    if args.file:
        with open(args.file) as f:
            raw_input = f.read()
    else:
        raw_input = sys.stdin.read()

    # Validate JSON
    try:
        data = validate_json(raw_input)
    except ValueError as e:
        print(json.dumps({"success": False, "error": f"Invalid JSON: {e}"}))
        sys.exit(1)

    # Validate only mode
    if args.validate_only:
        try:
            validate_handoff(data)
            print(json.dumps({"success": True, "valid": True}))
        except Exception as e:
            print(json.dumps({"success": False, "error": str(e)}))
            sys.exit(1)
        return

    # Process handoff
    try:
        result = receive_handoff(data)
        print(json.dumps(result))
    except Exception as e:
        print(json.dumps({"success": False, "error": str(e)}))
        sys.exit(1)


if __name__ == "__main__":
    main()
```

**Validation:**
```bash
echo '{"source": "test", "payload": {"message": "hello"}}' | python -m postal.receive --validate-only
```

### Task 2.2: Add Handoff Schema

**File:** `core/schemas.py` (add function)

```python
def validate_handoff(data: dict) -> dict:
    """Validate handoff schema."""
    required = ["source", "payload"]
    for field in required:
        if field not in data:
            raise ValueError(f"Missing required field: {field}")

    # Sanitize strings
    if "payload" in data and isinstance(data["payload"], dict):
        if "message" in data["payload"]:
            data["payload"]["message"] = sanitize_input(data["payload"]["message"])

    # Set defaults
    data.setdefault("destination", "controltower")
    data.setdefault("priority", "normal")

    return data
```

---

## Sprint 3: Grok Adapter

**Goal:** Create Embassy adapter for xAI Grok API.

### Task 3.1: Create Grok Adapter

**File:** `embassy/grok/adapter.py`

```python
"""
Grok Embassy Adapter

xAI Grok API for financial analysis.
- Model: grok-4.1
- Context: 2M tokens
- Cost: $0.20 input / $0.50 output per 1M
"""

import os
from pathlib import Path
from typing import Optional, AsyncIterator
import httpx

from ..base import (
    EmbassyAdapter,
    ExecutionRequest,
    ExecutionResponse,
    Capabilities,
    Message,
)


class GrokAdapter(EmbassyAdapter):
    """xAI Grok adapter for financial analysis."""

    name = "grok"
    provider = "xai"

    API_BASE = "https://api.x.ai/v1"

    MODEL_MAP = {
        "grok-4.1": "grok-4.1",
        "grok-beta": "grok-beta",
    }

    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key or self._load_api_key()

    def _load_api_key(self) -> Optional[str]:
        """Load API key from secrets."""
        # Check env
        if key := os.environ.get("XAI_API_KEY"):
            return key

        # Check secrets file
        secrets = Path.home() / ".secrets" / "MASTER_KEYS.env"
        if secrets.exists():
            for line in secrets.read_text().splitlines():
                if line.startswith("XAI_API_KEY=") or line.startswith("export XAI_API_KEY="):
                    return line.split("=", 1)[1].strip().strip('"').strip("'")

        return None

    @property
    def available(self) -> bool:
        return bool(self.api_key)

    def capabilities(self) -> Capabilities:
        return Capabilities(
            streaming=True,
            function_calling=True,
            vision=False,
            max_tokens=131072,  # 128K output
            context_window=2097152,  # 2M context
        )

    async def execute(self, request: ExecutionRequest) -> ExecutionResponse:
        """Execute Grok inference request."""
        if not self.api_key:
            raise RuntimeError("XAI_API_KEY not configured")

        model = request.metadata.get("model", "grok-4.1")

        messages = [
            {"role": m.role, "content": m.content}
            for m in request.messages
        ]

        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{self.API_BASE}/chat/completions",
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": model,
                    "messages": messages,
                    "max_tokens": request.max_tokens or 4096,
                    "temperature": request.temperature or 0.7,
                },
                timeout=120.0,
            )

            response.raise_for_status()
            data = response.json()

        return ExecutionResponse(
            content=data["choices"][0]["message"]["content"],
            model=model,
            usage={
                "prompt_tokens": data["usage"]["prompt_tokens"],
                "completion_tokens": data["usage"]["completion_tokens"],
            },
        )

    async def stream(self, request: ExecutionRequest) -> AsyncIterator[str]:
        """Stream Grok response."""
        if not self.api_key:
            raise RuntimeError("XAI_API_KEY not configured")

        model = request.metadata.get("model", "grok-4.1")

        messages = [
            {"role": m.role, "content": m.content}
            for m in request.messages
        ]

        async with httpx.AsyncClient() as client:
            async with client.stream(
                "POST",
                f"{self.API_BASE}/chat/completions",
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": model,
                    "messages": messages,
                    "max_tokens": request.max_tokens or 4096,
                    "temperature": request.temperature or 0.7,
                    "stream": True,
                },
                timeout=120.0,
            ) as response:
                async for line in response.aiter_lines():
                    if line.startswith("data: "):
                        data = line[6:]
                        if data == "[DONE]":
                            break
                        import json
                        chunk = json.loads(data)
                        if content := chunk["choices"][0]["delta"].get("content"):
                            yield content

    async def health_check(self) -> bool:
        """Check Grok API availability."""
        if not self.api_key:
            return False

        try:
            async with httpx.AsyncClient() as client:
                response = await client.get(
                    f"{self.API_BASE}/models",
                    headers={"Authorization": f"Bearer {self.api_key}"},
                    timeout=10.0,
                )
                return response.status_code == 200
        except Exception:
            return False
```

**Validation:**
```bash
python -c "from embassy.grok.adapter import GrokAdapter; print(GrokAdapter().available)"
```

### Task 3.2: Create `__init__.py` and Register

**File:** `embassy/grok/__init__.py`

```python
"""Grok Embassy Adapter."""
from .adapter import GrokAdapter

__all__ = ["GrokAdapter"]
```

Update `embassy/__init__.py`:
```python
from .grok import GrokAdapter

ADAPTERS["grok"] = GrokAdapter
```

---

## Sprint 4: Port MLX Integration

**Goal:** Update Port client to use MLX as primary provider.

### Task 4.1: Create MLX Client

**File:** `port/mlx_client.py`

```python
"""
MLX Client for Port

Thin wrapper around MLX adapter with fallback to Ollama.
"""

from typing import Optional
import logging

from embassy.mlx import MLXAdapter
from embassy.ollama import OllamaAdapter  # Existing adapter


logger = logging.getLogger("paradise.port.mlx")


class MLXClient:
    """MLX-first LLM client with Ollama fallback."""

    def __init__(self):
        self.mlx = MLXAdapter()
        self.ollama = OllamaAdapter()
        self._primary = "mlx" if self.mlx.available else "ollama"

    @property
    def primary_provider(self) -> str:
        return self._primary

    async def execute(self, task: str, tier: str = "balanced") -> str:
        """Execute task with automatic fallback."""
        from embassy.base import ExecutionRequest, Message

        request = ExecutionRequest(
            messages=[Message(role="user", content=task)],
            metadata={"tier": tier},
        )

        # Try MLX first
        if self.mlx.available:
            try:
                response = await self.mlx.execute(request)
                return response.content
            except Exception as e:
                logger.warning(f"MLX failed: {e}, falling back to Ollama")

        # Fallback to Ollama
        response = await self.ollama.execute(request)
        return response.content

    async def health_check(self) -> dict:
        """Check health of both providers."""
        mlx_healthy = await self.mlx.health_check() if self.mlx.available else False
        ollama_healthy = await self.ollama.health_check()

        return {
            "mlx": {
                "available": self.mlx.available,
                "healthy": mlx_healthy,
            },
            "ollama": {
                "available": True,  # Always available if installed
                "healthy": ollama_healthy,
            },
            "primary": self._primary,
        }
```

### Task 4.2: Update Port Client

**File:** `port/client.py` (modify)

Add MLX support to tier routing:
```python
# In get_provider() or route() method
def get_provider(self, tier: str, task_type: Optional[str] = None) -> str:
    """Get appropriate provider for tier."""
    # Check for MLX availability (Apple Silicon)
    if self.mlx_available and tier in ("fast", "balanced", "powerful", "code"):
        return "mlx"

    # Fall back to Ollama
    return "ollama"
```

---

## Sprint 5: Moltbot Skills

**Goal:** Create Moltbot skills to route messages to Paradise City.

### Task 5.1: Paradise Relay Skill

**Directory:** `~/.clawdbot/skills/paradise-relay/`

**File:** `skill.yaml`
```yaml
name: paradise-relay
version: 1.0.0
description: Routes messages to Paradise City Postal inbox

triggers:
  - pattern: "@paradise"
  - pattern: "!pc"
  - pattern: "^task:"
  - mention: true  # When bot is mentioned

parameters:
  priority:
    type: string
    default: normal
    enum: [urgent, high, normal, low]
  destination:
    type: string
    default: controltower
    enum: [controltower, factory, rnd]

actions:
  - type: shell
    command: |
      python ~/DEV/paradise-city/postal/receive.py <<EOF
      {
        "source": "moltbot",
        "destination": "{{ destination }}",
        "priority": "{{ priority }}",
        "payload": {
          "message": "{{ message }}",
          "sender": "{{ sender }}",
          "channel": "{{ channel }}",
          "timestamp": "{{ timestamp }}"
        }
      }
      EOF

response:
  success: "Message relayed to Paradise City ({{ handoff_id }})"
  failure: "Failed to relay message: {{ error }}"
```

### Task 5.2: Finance Sentinel Skill

**Directory:** `~/.clawdbot/skills/finance-sentinel/`

**File:** `skill.yaml`
```yaml
name: finance-sentinel
version: 1.0.0
description: Triggers Finance Sentinel operations

triggers:
  - pattern: "@finance"
  - pattern: "!fs"
  - schedule: "0 6 * * *"  # Daily 6 AM

commands:
  scan:
    description: Scan for trading opportunities
    action:
      type: shell
      command: |
        cd ~/DEV/finance-sentinel
        uv run python -m monitors.weather_bot scan

  daily:
    description: Run full daily cycle
    action:
      type: shell
      command: |
        cd ~/DEV/finance-sentinel
        uv run python -m monitors.weather_bot daily

  reddit:
    description: Scan Reddit intelligence
    action:
      type: shell
      command: |
        cd ~/DEV/finance-sentinel
        uv run python -m monitors.reddit_intel scan

  status:
    description: Show portfolio status
    action:
      type: shell
      command: |
        cd ~/DEV/finance-sentinel
        uv run python -m monitors.weather_bot status

response:
  format: markdown
```

### Task 5.3: Status Check Skill

**Directory:** `~/.clawdbot/skills/status-check/`

**File:** `skill.yaml`
```yaml
name: status-check
version: 1.0.0
description: Check status of Mini systems

triggers:
  - pattern: "@status"
  - pattern: "!status"

actions:
  - type: shell
    command: |
      echo "=== Paradise City ==="
      cd ~/DEV/paradise-city
      python -m streetsweeper sweep quick 2>/dev/null || echo "Sweeper not available"

      echo ""
      echo "=== Finance Sentinel ==="
      cd ~/DEV/finance-sentinel
      uv run python -m monitors.weather_bot status 2>/dev/null || echo "Weather bot not available"

      echo ""
      echo "=== System ==="
      uptime
      df -h / | tail -1

response:
  format: code
```

---

## Sprint 6: Finance Sentinel Migration

**Goal:** Update Finance Sentinel to use Grok for reasoning.

### Task 6.1: Create Grok Integration Module

**File:** `~/DEV/finance-sentinel/monitors/grok_client.py`

```python
"""
Grok Client for Finance Sentinel

Uses xAI Grok API for financial analysis.
"""

import os
from pathlib import Path
from typing import Optional
import httpx


class GrokClient:
    """Grok API client for financial reasoning."""

    API_BASE = "https://api.x.ai/v1"
    MODEL = "grok-4.1"

    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key or self._load_api_key()

    def _load_api_key(self) -> Optional[str]:
        """Load from secrets."""
        if key := os.environ.get("XAI_API_KEY"):
            return key

        secrets = Path.home() / ".secrets" / "MASTER_KEYS.env"
        if secrets.exists():
            for line in secrets.read_text().splitlines():
                if "XAI_API_KEY=" in line:
                    return line.split("=", 1)[1].strip().strip('"')
        return None

    def analyze_trading_opportunity(
        self,
        nws_forecast: dict,
        market_data: dict,
        reddit_signals: list[dict],
    ) -> dict:
        """Analyze trading opportunity with Grok."""
        if not self.api_key:
            raise RuntimeError("XAI_API_KEY not configured")

        prompt = f"""Analyze this weather trading opportunity:

NWS Forecast:
- Temperature: {nws_forecast.get('temp', 'N/A')}°F
- Uncertainty (σ): {nws_forecast.get('sigma', 'N/A')}°F
- City: {nws_forecast.get('city', 'N/A')}

Kalshi Market Data:
- Current price: {market_data.get('price', 'N/A')}
- Implied probability: {market_data.get('implied_prob', 'N/A')}%
- Market σ: {market_data.get('market_sigma', 'N/A')}°F

Reddit Signals ({len(reddit_signals)} total):
{self._format_signals(reddit_signals)}

Based on this data:
1. Should I place a paper trade? (BUY/SELL/HOLD)
2. What's your confidence level? (0-1)
3. What's the expected value?
4. What are the key risk factors?

Respond in JSON format:
{{"recommendation": "BUY|SELL|HOLD", "confidence": 0.0-1.0, "expected_value": "$X.XX", "reasoning": "...", "risk_factors": [...]}}
"""

        response = httpx.post(
            f"{self.API_BASE}/chat/completions",
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": self.MODEL,
                "messages": [{"role": "user", "content": prompt}],
                "max_tokens": 1024,
                "temperature": 0.3,  # Lower for more consistent analysis
            },
            timeout=60.0,
        )

        response.raise_for_status()
        content = response.json()["choices"][0]["message"]["content"]

        # Parse JSON from response
        import json
        import re

        # Extract JSON from response
        json_match = re.search(r'\{[^{}]*\}', content, re.DOTALL)
        if json_match:
            return json.loads(json_match.group())

        # Fallback: return raw content
        return {"raw_response": content, "recommendation": "HOLD", "confidence": 0.0}

    def _format_signals(self, signals: list[dict]) -> str:
        """Format Reddit signals for prompt."""
        if not signals:
            return "No relevant signals"

        lines = []
        for s in signals[:5]:  # Limit to 5
            lines.append(f"- [{s.get('subreddit', 'unknown')}] {s.get('title', 'N/A')[:80]}")
        return "\n".join(lines)
```

### Task 6.2: Update Weather Bot

**File:** `~/DEV/finance-sentinel/monitors/weather_bot.py` (modify)

Add Grok analysis to the scan workflow:
```python
# In scan() or daily() method
from .grok_client import GrokClient

def analyze_with_grok(self, opportunity: dict) -> dict:
    """Enhance opportunity analysis with Grok."""
    grok = GrokClient()

    if not grok.api_key:
        self.logger.warning("Grok not available, using local analysis only")
        return opportunity

    try:
        analysis = grok.analyze_trading_opportunity(
            nws_forecast=opportunity.get("nws", {}),
            market_data=opportunity.get("kalshi", {}),
            reddit_signals=self.get_reddit_signals(),
        )
        opportunity["grok_analysis"] = analysis
        return opportunity
    except Exception as e:
        self.logger.error(f"Grok analysis failed: {e}")
        return opportunity
```

---

## Sprint 7: Mini Deployment

**Goal:** Set up Mini for production operation.

### Task 7.1: Setup Script

**File:** `scripts/setup-mini.sh`

```bash
#!/bin/bash
# Mini Setup Script
# Run on fresh M4 Mini

set -e

echo "=== M4 Mini Setup for Paradise City ==="

# 1. System dependencies
echo "Installing system dependencies..."
xcode-select --install 2>/dev/null || true
brew install python@3.11 uv git

# 2. Clone repos
echo "Cloning repositories..."
mkdir -p ~/DEV
cd ~/DEV

if [ ! -d "paradise-city" ]; then
    git clone https://github.com/idirectships/paradise-city.git
fi

if [ ! -d "finance-sentinel" ]; then
    git clone https://github.com/idirectships/finance-sentinel.git
fi

# 3. Install MLX
echo "Installing MLX..."
pip install mlx-lm

# 4. Download MLX models
echo "Downloading MLX models..."
python -c "import mlx_lm; mlx_lm.load('mlx-community/Llama-3.2-3B-Instruct-4bit')"
python -c "import mlx_lm; mlx_lm.load('mlx-community/Llama-3.1-8B-Instruct-4bit')"

# 5. Install Ollama (fallback)
echo "Installing Ollama..."
curl -fsSL https://ollama.com/install.sh | sh
ollama pull llama3.2:3b
ollama pull llama3.1:8b

# 6. Install Moltbot
echo "Installing Moltbot..."
npx moltbot doctor

# 7. Setup Python environments
echo "Setting up Python environments..."
cd ~/DEV/paradise-city
uv sync

cd ~/DEV/finance-sentinel
uv sync

# 8. Create directories
echo "Creating runtime directories..."
mkdir -p ~/.autonomous/paradise-city/postal/inbox
mkdir -p ~/.autonomous/paradise-city/postal/tracking
mkdir -p ~/.autonomous/factory/tickets

# 9. Verify credentials
echo "Checking credentials..."
if [ ! -f ~/.secrets/MASTER_KEYS.env ]; then
    echo "WARNING: ~/.secrets/MASTER_KEYS.env not found!"
    echo "Copy from laptop: scp ~/.secrets/MASTER_KEYS.env mini:~/.secrets/"
fi

echo ""
echo "=== Setup Complete ==="
echo "Next steps:"
echo "1. Copy credentials from laptop"
echo "2. Install LaunchAgents"
echo "3. Test: python -m port.client status"
```

### Task 7.2: LaunchAgent Plist

**File:** `scripts/com.paradise-city.daemon.plist`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>com.paradise-city.daemon</string>

    <key>ProgramArguments</key>
    <array>
        <string>/Users/dru/DEV/paradise-city/scripts/run-daemon.sh</string>
        <string>start</string>
    </array>

    <key>WorkingDirectory</key>
    <string>/Users/dru/DEV/paradise-city</string>

    <key>RunAtLoad</key>
    <true/>

    <key>KeepAlive</key>
    <dict>
        <key>SuccessfulExit</key>
        <false/>
    </dict>

    <key>StandardOutPath</key>
    <string>/Users/dru/.autonomous/paradise-city/logs/daemon.log</string>

    <key>StandardErrorPath</key>
    <string>/Users/dru/.autonomous/paradise-city/logs/daemon.error.log</string>

    <key>EnvironmentVariables</key>
    <dict>
        <key>PATH</key>
        <string>/usr/local/bin:/usr/bin:/bin:/opt/homebrew/bin</string>
        <key>PYTHONPATH</key>
        <string>/Users/dru/DEV/paradise-city</string>
    </dict>
</dict>
</plist>
```

---

## Sprint 8: Testing & Validation

**Goal:** End-to-end testing of all integrations.

### Task 8.1: Integration Test Script

**File:** `scripts/test-mini-integration.sh`

```bash
#!/bin/bash
# Mini Integration Test
# Validates all systems are working

set -e

echo "=== Mini Integration Tests ==="

# Test 1: MLX
echo "1. Testing MLX..."
python -c "
from embassy.mlx import MLXAdapter
adapter = MLXAdapter()
assert adapter.available, 'MLX not available'
print('   MLX: OK')
"

# Test 2: Ollama
echo "2. Testing Ollama..."
curl -s http://localhost:11434/api/tags > /dev/null && echo "   Ollama: OK" || echo "   Ollama: FAILED"

# Test 3: Grok
echo "3. Testing Grok..."
python -c "
from embassy.grok import GrokAdapter
adapter = GrokAdapter()
if adapter.available:
    print('   Grok: OK')
else:
    print('   Grok: NOT CONFIGURED (optional)')
"

# Test 4: Postal Receive
echo "4. Testing Postal Receive..."
RESULT=$(echo '{"source": "test", "payload": {"message": "test"}}' | python -m postal.receive --validate-only)
echo "$RESULT" | grep -q '"valid": true' && echo "   Postal: OK" || echo "   Postal: FAILED"

# Test 5: Paradise City Health
echo "5. Testing Paradise City..."
python -m streetsweeper sweep quick > /dev/null 2>&1 && echo "   Sweeper: OK" || echo "   Sweeper: FAILED"

# Test 6: Finance Sentinel
echo "6. Testing Finance Sentinel..."
cd ~/DEV/finance-sentinel
uv run python -m monitors.weather_bot status > /dev/null 2>&1 && echo "   Finance: OK" || echo "   Finance: FAILED"

# Test 7: Moltbot
echo "7. Testing Moltbot..."
moltbot --version > /dev/null 2>&1 && echo "   Moltbot: OK" || echo "   Moltbot: NOT INSTALLED"

echo ""
echo "=== Tests Complete ==="
```

### Task 8.2: Success Criteria Checklist

```markdown
## Validation Checklist

### Core Systems
- [ ] MLX loads models and generates responses (230+ tok/s)
- [ ] Ollama fallback works when MLX unavailable
- [ ] Grok API connects and returns analysis
- [ ] Postal receive endpoint accepts handoffs
- [ ] Paradise City daemon starts and processes tickets

### Integrations
- [ ] Moltbot skill "paradise-relay" sends to Postal inbox
- [ ] Moltbot skill "finance-sentinel" triggers scans
- [ ] Finance Sentinel uses Grok for analysis
- [ ] Slack approvals work via Socket Mode

### Communication
- [ ] GitHub webhooks trigger Mini actions
- [ ] Slack messages reach Moltbot
- [ ] Slack alerts sent from Mini reach laptop
- [ ] Notion updates visible on both machines

### Performance
- [ ] MLX inference: 200+ tokens/sec
- [ ] Handoff processing: <5 seconds
- [ ] Grok analysis: <30 seconds
- [ ] Memory usage: <16GB under load
```

---

## File Summary

| Sprint | New Files | Modified Files |
|--------|-----------|----------------|
| 1 | `embassy/mlx/adapter.py`, `embassy/mlx/__init__.py` | `embassy/__init__.py` |
| 2 | `postal/receive.py` | `core/schemas.py` |
| 3 | `embassy/grok/adapter.py`, `embassy/grok/__init__.py` | `embassy/__init__.py` |
| 4 | `port/mlx_client.py` | `port/client.py` |
| 5 | `~/.clawdbot/skills/*/skill.yaml` (3 skills) | - |
| 6 | `~/DEV/finance-sentinel/monitors/grok_client.py` | `monitors/weather_bot.py` |
| 7 | `scripts/setup-mini.sh`, `scripts/*.plist` | - |
| 8 | `scripts/test-mini-integration.sh` | - |

---

**Ready for Review.**

