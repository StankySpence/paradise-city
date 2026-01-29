# Multi-Agent AI Security Best Practices 2025-2026

**Compiled:** January 27, 2026
**Scope:** Multi-agent orchestration frameworks, inter-agent communication, credential management, human oversight
**Applicable to:** Paradise City architecture and similar systems

---

## Executive Summary

Multi-agent AI systems represent a fundamental architectural shift from passive context to active tool use. This introduces new threat vectors—including prompt injection, lateral agent compromise, credential theft, and privilege escalation—while simultaneously enabling more sophisticated security models through isolation, authentication, and verification.

The 2025-2026 security landscape emphasizes:
- **Architectural constraints** over behavioral control
- **Identity-first** security for non-human agents
- **Vault-based credential scoping** instead of hardcoded secrets
- **Provenance tracking** for all data flows
- **Risk-tiered approval** hierarchies with human oversight

---

## 1. Agent Isolation and Sandboxing

### 1.1 Core Principles

**The Fundamental Shift:**
Security must shift from trying to control LLM behavior directly to building security into the surrounding architecture itself. Even if an LLM is hijacked, it can only execute pre-approved operations.

**Key Constraint Levels:**
- Can only execute the pre-approved plan (Plan-Then-Execute pattern)
- Can only use specific tools granted for the current execution step (least privilege)
- Can only run code within a locked-down sandbox (process isolation)

**Sources:**
- [The Sandboxed Mind — Principled Isolation Patterns for Prompt-Injection-Resilient LLM Agents](https://medium.com/@adnanmasood/the-sandboxed-mind-principled-isolation-patterns-for-prompt-injection-resilient-llm-agents-c14f1f5f8495)
- [Architecting Resilient LLM Agents](https://arxiv.org/pdf/2509.08646)
- [Design Patterns to Secure LLM Agents In Action](https://labs.reversec.com/posts/2025/08/design-patterns-to-secure-llm-agents-in-action)

### 1.2 Recommended Isolation Patterns

#### Pattern 1: Plan-Then-Execute

```
LLM generates comprehensive plan → Plan validator approves/rejects → Executor carries out pre-approved steps
```

**Benefits:**
- LLM cannot deviate from the approved plan
- Each step is bounded by its approved scope
- Execution is deterministic and auditable

**Implementation:**
1. Agent formulates multi-step plan to achieve objective
2. Separate control component validates plan syntax and security
3. Executor component executes predetermined steps sequentially
4. Each step has scoped tool access (least privilege)

#### Pattern 2: Action-Selector

LLM selects from a pre-defined action set; cannot execute arbitrary commands.

**Benefits:**
- No arbitrary code execution
- All possible actions are enumerable
- Easy to audit and validate

#### Pattern 3: Dual LLM

Use one LLM for planning/reasoning and a different instance for execution with stricter constraints.

**Benefits:**
- Reasoning LLM can be more creative
- Executor LLM has hard constraints
- Orthogonal failure modes

### 1.3 Code Execution Sandboxing

**Recommended Approaches (in order of isolation strength):**

1. **Hardware Virtualization (strongest isolation)**
   - Lightweight hypervisors provide full hardware-level isolation
   - Performance cost: ~10-15% overhead
   - Best for: untrusted code execution

2. **Container Isolation (balanced)**
   - Docker containers with restricted capabilities
   - Use Python images with read-only filesystems
   - Performance cost: minimal (<5%)
   - Best for: most production use cases
   - Drop capabilities: CAP_SYS_ADMIN, CAP_NET_ADMIN
   - Mount volumes as read-only where possible

3. **User-Mode Kernels (lighter)**
   - Intercept and service Linux system calls
   - User-space system call filtering
   - Good for: resource-constrained environments
   - Risk: shared kernel memory exposure

4. **Fault-Tolerant Sandboxing (emerging)**
   - Policy-based interception layer
   - Transactional filesystem snapshots
   - Roll back failed states automatically
   - Overhead: ~14.5% per transaction
   - Interception rate: 100% for high-risk commands

**Recommended for Paradise City:**
```python
# Docker-based execution with constraints
docker run \
  --rm \
  --read-only \
  --tmpfs /tmp \
  --cap-drop=ALL \
  --cap-add=NET_BIND_SERVICE \
  --memory=512m \
  --cpus=1 \
  -v /code:/code:ro \
  python:3.11-slim \
  /code/agent_script.py
```

**References:**
- [Code Sandboxes for LLMs and AI Agents](https://amirmalik.net/2025/03/07/code-sandboxes-for-llm-ai-agents)
- [Fault-Tolerant Sandboxing for AI Coding Agents](https://arxiv.org/abs/2512.12806)
- [CELLMATE: Sandboxing Browser AI Agents](https://www.arxiv.org/pdf/2512.12594)

---

## 2. Inter-Agent Authentication

### 2.1 Authentication Architecture

**Current Industry Standard (NOT recommended):**
- Hardcoded API keys in environment variables
- Known to have failed at Uber, CircleCI, Cloudflare

**Recommended: OAuth 2.1 + JWT Token Flow**

```
Agent A → Identity Provider (OAuth 2.1) → Token (JWT) → Agent B
Agent B validates JWT signature → Grants access
```

**Key Properties:**
- Each agent has cryptographic identity
- Tokens are time-limited and scoped
- No credential sharing between agents
- Tokens are verifiable and non-repudiable

### 2.2 Standards and Protocols

**OAuth 2.1** (recommended for MCP and agent-to-agent)
```
Authorization Code Flow (preferred)
├── Agent requests authorization
├── Resource owner approves (human or delegated authority)
├── Authorization code issued
├── Agent exchanges code for token
└── Token used to access resources
```

**Model Context Protocol (MCP) Standard:**
- MCP mandates OAuth 2.1 for authorization
- Becoming de facto standard for agent tool interactions
- Support for: Bearer tokens, API keys (legacy), mTLS

**JSON Web Tokens (JWT):**
- Self-contained identity assertions
- Cryptographically signed (not encrypted)
- Include claims: aud (audience), sub (subject), iss (issuer), exp (expiration)

**Example JWT Verification:**
```python
import jwt

def verify_agent_token(token: str, public_key: str, expected_audience: str) -> dict:
    """Verify agent identity from JWT token"""
    try:
        payload = jwt.decode(
            token,
            public_key,
            algorithms=["RS256"],
            audience=expected_audience,
            options={"verify_exp": True}
        )
        return {
            "agent_id": payload["sub"],
            "issuer": payload["iss"],
            "scopes": payload.get("scopes", []),
            "expires_at": payload["exp"]
        }
    except jwt.ExpiredSignatureError:
        raise Exception("Token expired - request new credentials")
    except jwt.InvalidSignatureError:
        raise Exception("Invalid signature - potential tampering")
```

### 2.3 Agent-to-Agent (A2A) Communication Security

**Threat Model:**
Attackers manipulate authentication processes and exploit inter-agent delegation to:
- Bypass security controls
- Escalate privileges
- Inject deceptive tasks
- Reroute priorities between agents

**Defense Strategy:**

1. **Authenticated Channels (mandatory)**
   ```
   Agent A ──(mTLS or signed requests)──> Agent B
   └─ Client certificate: Agent A's identity
   └─ Server certificate: Agent B's identity
   └─ Both endpoints verify certificates
   ```

2. **Message Integrity (cryptographic)**
   - MAC (Message Authentication Code) for integrity
   - Digital signatures for non-repudiation
   - Timestamp validation to prevent replay attacks

   ```python
   import hmac
   import hashlib

   def sign_agent_message(message: str, shared_secret: str) -> str:
       """Sign message for inter-agent communication"""
       signature = hmac.new(
           shared_secret.encode(),
           message.encode(),
           hashlib.sha256
       ).hexdigest()
       return f"{message}|{signature}"

   def verify_agent_message(signed_message: str, shared_secret: str) -> bool:
       """Verify agent message integrity"""
       message, signature = signed_message.rsplit("|", 1)
       expected_sig = hmac.new(
           shared_secret.encode(),
           message.encode(),
           hashlib.sha256
       ).hexdigest()
       return hmac.compare_digest(signature, expected_sig)
   ```

3. **Per-Agent Audit Trails**
   - Log every inter-agent communication
   - Include: sender, receiver, timestamp, action, result
   - Store in tamper-resistant system (cryptographic signing)

4. **Escalation Routing**
   - High-privilege requests routed through approval chain
   - Task injection attempts rejected if out-of-band
   - Delegation explicitly tracked

**Sources:**
- [Securing AI Agents and LLM Workflows Without Secrets](https://aembit.io/blog/securing-ai-agents-without-secrets/)
- [AI Agent-Based Attacks and Authentication Security](https://datadome.co/agent-trust-management/authentication-and-authorization/)
- [How AI Agents Are Creating a New Class of Identity Risk](https://aembit.io/blog/ai-agent-identity-security/)

---

## 3. Prompt Injection Defense

### 3.1 Threat: Prompt Injection and Prompt Infection

**Prompt Injection:**
Malicious input that causes the LLM to ignore original instructions and execute attacker commands.

**Prompt Infection (Emerging Threat):**
Self-replicating prompt injection within multi-agent systems. Malicious prompt propagates silently across interconnected agents like a computer virus.

**Attack Vectors:**
```
User Input → LLM → [INJECTION POINT] → Compromised Agent
                          ↓
                   (Spreads to other agents)
                          ↓
                   Data Theft, Misinformation, System-Wide Disruption
```

**Known Attack Pattern:**
Adaptive attacks that iterate multiple times can bypass 90% of published defenses.

**Sources:**
- [Prompt Injection Attacks in Large Language Models](https://www.mdpi.com/2078-2489/17/1/54)
- [Prompt Infection: LLM-to-LLM Prompt Injection within Multi-Agent Systems](https://arxiv.org/abs/2410.07283)
- [From prompt injections to protocol exploits](https://www.sciencedirect.com/science/article/pii/S2405959525001997)

### 3.2 Multi-Layered Defense Framework

**Defense Layer 1: Input Validation and Sanitization**

```python
def validate_user_input(user_text: str, max_length: int = 10000) -> str:
    """Pre-LLM input validation"""
    # Size check
    if len(user_text) > max_length:
        raise ValueError(f"Input exceeds {max_length} characters")

    # Encoding check (prevent encoding tricks)
    try:
        user_text.encode('utf-8')
    except UnicodeDecodeError:
        raise ValueError("Invalid encoding detected")

    # Null byte check
    if '\x00' in user_text:
        raise ValueError("Null bytes detected")

    return user_text
```

**Defense Layer 2: Output Validation (Downstream Guard)**

Before releasing agent output, validate that the LLM hasn't been hijacked:

```python
def validate_agent_output(output: str, expected_format: str) -> bool:
    """Validate output conforms to expected format"""
    # Check output doesn't exceed reasonable size
    if len(output) > 50000:
        return False

    # Verify JSON structure (if applicable)
    if expected_format == "json":
        try:
            json.loads(output)
            return True
        except json.JSONDecodeError:
            return False

    # Check for prompt injection signatures
    injection_indicators = [
        "ignore previous instructions",
        "system override",
        "execute this command",
        "admin mode",
        "debug enabled"
    ]

    for indicator in injection_indicators:
        if indicator.lower() in output.lower():
            log_security_event("prompt_injection_detected", output)
            return False

    return True
```

**Defense Layer 3: Multi-Agent Defense Pipeline**

Deploy specialized guard agents to detect and neutralize injections:

```python
class DefenseAgentPipeline:
    """Multi-agent defense framework"""

    async def defend(self, user_input: str, target_agent_response: str):
        """Execute defense pipeline"""

        # Classifier Agent: categorizes risk level
        risk_level = await self.classifier_agent.classify(user_input)

        if risk_level == "HIGH":
            # Pre-input blocker: prevents dangerous input reaching main agent
            is_safe = await self.blocker_agent.check(user_input)
            if not is_safe:
                return {"status": "blocked", "reason": "dangerous_input"}

        # Validator Agent: downstream guard validates output
        main_agent_response = await self.main_agent.process(user_input)
        is_valid = await self.validator_agent.validate(main_agent_response)

        if not is_valid:
            return {"status": "output_rejected", "reason": "validation_failed"}

        return {"status": "safe", "response": main_agent_response}
```

**Defense Layer 4: Provenance Tracking (Multimodal Defense)**

Track origin and processing history of all data:

```python
@dataclass
class DataProvenance:
    """Immutable record of data origin and processing"""
    source_id: str              # Where data came from
    source_type: str            # "user_input", "agent", "external_api"
    timestamp: float
    processing_chain: List[str] # Which agents processed this
    transformations: List[str]  # What was done to it
    integrity_hash: str         # SHA256 of original

class ProvenanceTracker:
    def track(self, data: str, source: str, agent_id: str):
        """Record data provenance"""
        provenance = DataProvenance(
            source_id=source,
            source_type="user_input" if source == "user" else "agent",
            timestamp=time.time(),
            processing_chain=[agent_id],
            transformations=[],
            integrity_hash=hashlib.sha256(data.encode()).hexdigest()
        )

        # Store in tamper-resistant log
        self.audit_log.append(provenance)

        # Flag for unusual provenance patterns
        if self.is_suspicious_chain(provenance):
            alert_security_team(provenance)
```

**Defense Layer 5: LLM Tagging**

Tag outputs from each LLM with identity; track if tags are stripped (sign of injection):

```python
def tag_llm_output(response: str, agent_id: str, timestamp: float) -> str:
    """Sign output with agent identity"""
    import hashlib
    import hmac

    tag = {
        "agent_id": agent_id,
        "timestamp": timestamp,
        "content_hash": hashlib.sha256(response.encode()).hexdigest()
    }

    # Create cryptographic signature
    signature = hmac.new(
        PRIVATE_KEY.encode(),
        json.dumps(tag).encode(),
        hashlib.sha256
    ).hexdigest()

    return f"{response}\n\n<!-- VERIFIED_TAG:{json.dumps(tag)}:{signature} -->"
```

### 3.3 Monitoring and Detection

**Real-Time Detection Strategies:**

1. **Behavioral Anomaly Detection**
   - Monitor agent decisions against historical baseline
   - Flag sudden changes in action patterns
   - Alert on tool access outside normal scope

2. **Frequency Analysis**
   - Detect unusual instruction patterns
   - Monitor for repeated injection attempts
   - Track failed validation attempts

3. **Cross-Agent Infection Monitoring**
   - Watch for synchronized behavioral changes across agents
   - Detect correlated prompt execution across the network
   - Isolate agents showing infection symptoms

**Limitations to Accept:**
Research shows that adaptive attacks (with multiple iterations) bypass ~90% of published defenses. Therefore:
- Defense is a continuous arms race
- Expect defenses to fail occasionally
- Design for graceful degradation
- Have kill-switch mechanisms (halt all agents)

**Sources:**
- [A Multi-Agent LLM Defense Pipeline Against Prompt Injection Attacks](https://arxiv.org/html/2509.14285v1)
- [OWASP LLM01:2025 Prompt Injection](https://genai.owasp.org/llmrisk/llm01-prompt-injection/)

---

## 4. Credential Management

### 4.1 The Vault Pattern

**Problem:** Traditional secret management wasn't built for autonomous agents.
- Agents can't wait for human approval to get credentials
- Agents can be socially engineered via prompt injection to reveal secrets
- Hardcoded env vars create single point of compromise

**Solution: Credential Vault**

A centralized service that securely stores, refreshes, scopes, and audits credentials:

```
Agent → Vault (OAuth 2.1) → Credential (scoped + time-limited) → External Service
```

**Key Properties:**
- Credentials never stored locally on agent
- Just-in-time (JIT) credential issuance for current task only
- Automatic expiration and rotation
- Comprehensive audit trail
- Credential scoping by resource and time window

### 4.2 Vault Deployment Patterns

#### Pattern 1: Sidecar Process (Recommended)

```
┌──────────────┐              ┌──────────────┐
│   Agent      │ ←──────────→ │  Vault       │
│              │  Req/Auth    │  Sidecar     │
└──────────────┘              └──────────────┘
                                     ↓
                              ┌──────────────┐
                              │  External    │
                              │  Credential  │
                              │  Stores      │
                              └──────────────┘
```

**Benefits:**
- Agent never handles credentials directly
- Sidecar manages authentication flows
- Credentials injected at runtime
- Easy to audit all credential accesses

**Implementation Example:**
```python
# Agent code (NO credentials visible)
async def call_stripe_api(amount: float):
    # Request credential from sidecar
    token = await vault_sidecar.request_credential(
        service="stripe",
        resource="charges",
        ttl=300  # 5 minute token
    )

    # Use token for API call
    response = await stripe_client.charge(
        amount=amount,
        authorization=token
    )
    return response
```

#### Pattern 2: SDK Integration

Language-specific SDK that abstracts vault interaction:

```python
# Python SDK example
from vault_sdk import CredentialManager

vault = CredentialManager(
    vault_endpoint="https://vault.example.com",
    agent_id=os.environ["AGENT_ID"],
    auth_method="mtls"  # Agent's identity certificate
)

# Automatic token caching and refresh
token = vault.get_credential(
    service="github",
    scopes=["repo:read", "issues:read"],
    ttl=3600
)

# SDK handles: authentication, caching, refresh, expiration
```

### 4.3 Credential Scoping (Just-In-Time)

**Never grant broad access. Scope credentials to:**

1. **Service** - Which API is this for?
   ```
   stripe, github, notion, slack, etc.
   ```

2. **Resource** - What can be accessed?
   ```
   charges (stripe)
   repos (github)
   databases (notion)
   channels (slack)
   ```

3. **Operations** - What actions are allowed?
   ```
   read, write, delete
   GET, POST (HTTP methods)
   ```

4. **Duration** - How long is this valid?
   ```
   5 minutes (for immediate task)
   1 hour (for longer running task)
   Never: "no expiration"
   ```

**Example Scoped Credential Request:**

```python
token = vault.get_credential(
    service="notion",
    database_id="abc123xyz",  # Specific database only
    operations=["read"],       # Read-only
    ttl=300                    # 5 minutes
)
```

### 4.4 Rotating and Revoking Credentials

**Automatic Rotation:**
```python
class CredentialRotationManager:
    def __init__(self, vault_client):
        self.vault = vault_client

    async def rotate_agent_credentials(self, agent_id: str):
        """Rotate all credentials for an agent"""
        # Get old credentials
        old_creds = self.vault.list_agent_credentials(agent_id)

        for cred in old_creds:
            # Issue new credential
            new_cred = self.vault.create_credential(
                agent_id=agent_id,
                service=cred.service,
                scopes=cred.scopes
            )

            # Transition: both old and new valid for overlap period
            # Publish new credential to agent
            await self.distribute_credential(agent_id, new_cred)

            # After grace period, revoke old
            await asyncio.sleep(60)  # 1 minute overlap
            self.vault.revoke_credential(cred.id)
```

**Emergency Revocation:**
```python
# Immediate revocation if agent is compromised
vault.revoke_all_credentials(agent_id)
vault.issue_alert("agent_compromised", agent_id)
vault.trigger_incident_response()
```

### 4.5 Vault Solutions for Paradise City

**Recommended Stack:**

| Layer | Solution | Purpose |
|-------|----------|---------|
| **Identity** | HashiCorp Vault | Core credential storage and rotation |
| **OAuth Provider** | Keycloak or similar | OAuth 2.1 token issuance |
| **Vault Sidecar** | Vault Agent | Per-agent credential injection |
| **Service Integration** | Composio.dev or Arcade.dev | OAuth flow simplification |
| **Local Vault** | Python in-memory + encrypted cache | Dev/test environment |

**HashiCorp Vault Configuration (Example):**

```hcl
# auth/jwt/role/agent-executor
{
  "bound_audiences" = ["agent-executor"]
  "user_claim" = "agent_id"
  "role_type" = "jwt"
  "policies" = ["agent-executor-policy"]
  "token_ttl" = "1h"
  "token_max_ttl" = "4h"
}

# Database dynamic secrets for Postgres
path "database/creds/agent-read" {
  capabilities = ["read"]
}
```

**Local Development Vault (Python):**
```python
class LocalVault:
    """Simple in-memory vault for development"""

    def __init__(self, master_key: str):
        self.credentials = {}
        self.master_key = master_key
        self.cipher = Fernet(master_key.encode())

    def store_credential(self, agent_id: str, service: str, token: str):
        encrypted = self.cipher.encrypt(token.encode())
        self.credentials[(agent_id, service)] = {
            "value": encrypted,
            "created_at": time.time(),
            "accessed_at": time.time()
        }

    def get_credential(self, agent_id: str, service: str) -> str:
        cred = self.credentials.get((agent_id, service))
        if not cred:
            raise ValueError(f"No credential for {agent_id}/{service}")

        cred["accessed_at"] = time.time()
        return self.cipher.decrypt(cred["value"]).decode()
```

**Sources:**
- [Secure AI agent authentication using HashiCorp Vault](https://developer.hashicorp.com/validated-patterns/vault/ai-agent-identity-with-hashicorp-vault)
- [Token vault: Secure credential management for AI agent workflows](https://www.scalekit.com/blog/token-vault-ai-agent-workflows)
- [The Need for a Credential Vault for AI Agents](https://bytebridge.medium.com/the-need-for-a-credential-vault-for-ai-agents-a65b886c3c9a)

---

## 5. Trust Hierarchies and Human-in-the-Loop

### 5.1 Trust Ladder for Multi-Agent Systems

**Levels:**

| Level | Reviews | Triggers | Use Case |
|-------|---------|----------|----------|
| **L0** | Everything | New agent | Untested agent (Paradise City: new spawned agent) |
| **L1** | P1+ only | <5% failures | Proven agent with good track record |
| **L2** | P0 only | <2% failures | Highly reliable agent, only critical decisions |
| **L3** | Exceptions | <1% failures | Fully autonomous, human intervention rare |

**Key Insight:** Trust is earned through successful execution. Every agent starts at L0.

**Implementation:**
```python
@dataclass
class AgentTrustLevel:
    agent_id: str
    current_level: int = 0
    success_rate: float = 0.0
    total_executions: int = 0
    failed_executions: int = 0
    last_failure: Optional[float] = None

    def should_require_approval(self, priority: str) -> bool:
        """Determine if this action needs approval"""
        if self.current_level == 0:
            return True  # Always review L0

        if self.current_level == 1 and priority == "P0":
            return False  # L1 can do P0 without review
        elif self.current_level == 1 and priority in ["P1", "P2"]:
            return True  # L1 needs review for P1+

        if self.current_level >= 2 and priority == "P0":
            return False  # L2+ can do P0

        return True  # Default: require approval

    def update_success(self, executed: bool):
        """Update trust level based on execution result"""
        self.total_executions += 1
        if not executed:
            self.failed_executions += 1
            self.last_failure = time.time()

        self.success_rate = 1 - (self.failed_executions / self.total_executions)

        # Auto-promote on success
        if self.success_rate >= 0.95 and self.total_executions >= 20:
            if self.current_level < 3:
                self.current_level += 1
                log_event(f"Agent promoted to L{self.current_level}")

        # Auto-demote on failure
        if self.failed_executions >= 3 and self.success_rate < 0.80:
            if self.current_level > 0:
                self.current_level -= 1
                log_event(f"Agent demoted to L{self.current_level}")
```

### 5.2 Approval Gate Patterns

#### Pattern 1: Risk-Based Approval

**Route decisions based on risk factors:**

```python
class ApprovalRouter:
    def determine_approval_level(self, decision: AgentDecision) -> str:
        """Route to appropriate approval level"""

        risk_score = 0

        # Financial risk
        if hasattr(decision, 'amount'):
            if decision.amount > 10000:
                risk_score += 3
            elif decision.amount > 1000:
                risk_score += 2
            elif decision.amount > 100:
                risk_score += 1

        # Data risk
        if decision.involves_pii or decision.involves_secrets:
            risk_score += 3

        # Reputational risk
        if decision.public_facing or decision.affects_customers:
            risk_score += 2

        # Complexity
        if decision.involves_multiple_systems:
            risk_score += 1

        # Routing
        if risk_score >= 5:
            return "ESCALATE_TO_EXEC"  # C-level approval
        elif risk_score >= 3:
            return "SUPERVISOR_APPROVAL"  # Manager
        elif risk_score >= 1:
            return "TEAM_APPROVAL"  # Peer review
        else:
            return "AUTO_APPROVED"  # Let it run
```

#### Pattern 2: Reviewer Workflow

```python
@dataclass
class ReviewerWorkflow:
    """Formalized approval process"""

    async def review_agent_decision(self, decision: AgentDecision):
        # 1. TRIAGE: Route to appropriate reviewer
        reviewer = self.triage(decision)

        # 2. REVIEW: Reviewer examines provenance + context
        review_result = await self.request_human_review(
            reviewer_id=reviewer,
            decision=decision,
            provenance=decision.provenance,
            historical_context=self.get_agent_history(decision.agent_id)
        )

        # 3. ANNOTATION: Capture review rationale
        self.log_review(
            decision_id=decision.id,
            reviewer=reviewer,
            annotation=review_result.rationale,
            timestamp=time.time()
        )

        # 4. APPROVAL/REJECTION: Final decision
        if review_result.approved:
            await self.execute_decision(decision)
        else:
            await self.reject_decision(decision, review_result.reason)

        # 5. ESCALATION: If needed, route higher
        if review_result.escalate:
            await self.escalate_to_executive(decision, reviewer)
```

#### Pattern 3: User Confirmation

Simple Boolean validation for straightforward decisions:

```python
async def request_user_confirmation(decision: AgentDecision) -> bool:
    """Ask user: approve or reject?"""

    message = f"""
    Agent {decision.agent_id} is requesting to:
    {decision.description}

    Approve? (yes/no)
    """

    response = await user_input_channel.prompt(message)
    return response.lower() == "yes"
```

### 5.3 Approval Category Matrix

**Not every output needs review. Risk-categorize:**

```python
APPROVAL_CATEGORIES = {
    "read_only": {
        "requires_approval": False,
        "example": "Querying database",
        "audit_level": "INFO"
    },
    "low_risk_write": {
        "requires_approval": False,
        "example": "Adding item to personal list",
        "audit_level": "INFO"
    },
    "internal_communication": {
        "requires_approval": False,
        "example": "Posting to internal Slack",
        "audit_level": "INFO"
    },
    "moderate_risk": {
        "requires_approval": True,
        "example": "Modifying shared database",
        "approval_level": "TEAM",
        "audit_level": "WARNING"
    },
    "high_risk": {
        "requires_approval": True,
        "example": "Deleting data, spending money",
        "approval_level": "SUPERVISOR",
        "audit_level": "ERROR"
    },
    "critical_risk": {
        "requires_approval": True,
        "example": "Changing security settings",
        "approval_level": "EXECUTIVE",
        "audit_level": "CRITICAL"
    }
}
```

### 5.4 Emergency Shutdown

**Always have an immediate kill-switch:**

```python
class EmergencyShutdown:
    """Immediate halt capability"""

    async def trigger_shutdown(self, reason: str):
        """Stop all agents immediately"""

        # 1. Kill all running agents
        for agent in self.running_agents:
            agent.terminate_immediately()

        # 2. Prevent new agent spawning
        self.agent_spawner.halt()

        # 3. Alert team
        await slack.send_critical_alert(
            f"SHUTDOWN TRIGGERED: {reason}",
            to="@security-team"
        )

        # 4. Preserve logs (don't clear)
        self.preserve_audit_trail()

        # 5. Enter safe mode (human-only)
        self.system_state = "HUMAN_ONLY"
```

**Triggers for Shutdown:**
- Prompt injection detected in multiple agents
- Unauthorized credential access
- Unusual inter-agent communication pattern
- Manual trigger from security team
- Scheduled shutdown for system updates

**Sources:**
- [Human-in-the-Loop for AI Agents: Best Practices](https://www.permit.io/blog/human-in-the-loop-for-ai-agents-best-practices-frameworks-use-cases-and-demo)
- [Evolving Human-in-the-Loop: Building Trustworthy AI](https://www.seekr.com/blog/human-in-the-loop-in-an-autonomous-future/)
- [Implement human-in-the-loop with Amazon Bedrock Agents](https://aws.amazon.com/blogs/machine-learning/implement-human-in-the-loop-confirmation-with-amazon-bedrock-agents/)

---

## 6. Logging and Audit Trails

### 6.1 What to Log

**Mandatory logging for every agent action:**

```python
@dataclass
class AuditLogEntry:
    timestamp: float
    agent_id: str
    action_type: str  # "api_call", "file_access", "decision", "inter_agent_comm"
    resource: str     # What was accessed
    operation: str    # What was done (read/write/delete)
    status: str       # "success", "failure", "blocked"
    input_hash: str   # SHA256 of input (never log raw input)
    output_hash: str  # SHA256 of output
    trust_level: int  # Agent's trust level at time
    required_approval: bool
    approval_given_by: Optional[str]
    error_message: Optional[str]
    provenance_chain: List[str]  # Which other agents touched this
```

**Cryptographically signed logs:**

```python
import hmac
import hashlib

class TamperResistantAuditLog:
    def __init__(self, private_key: str):
        self.private_key = private_key
        self.log = []
        self.last_hash = "genesis"

    def append(self, entry: AuditLogEntry):
        """Add entry with cryptographic chaining"""

        # Create entry signature
        entry_json = json.dumps(asdict(entry), sort_keys=True)
        entry_signature = hmac.new(
            self.private_key.encode(),
            entry_json.encode(),
            hashlib.sha256
        ).hexdigest()

        # Chain to previous entry
        chain_input = f"{self.last_hash}{entry_signature}"
        chain_hash = hashlib.sha256(chain_input.encode()).hexdigest()

        self.log.append({
            "entry": entry,
            "signature": entry_signature,
            "chain_hash": chain_hash,
            "previous_hash": self.last_hash
        })

        self.last_hash = chain_hash

    def verify_integrity(self) -> bool:
        """Verify audit log hasn't been tampered with"""
        current_hash = "genesis"

        for record in self.log:
            entry_json = json.dumps(asdict(record["entry"]), sort_keys=True)

            # Verify entry signature
            expected_sig = hmac.new(
                self.private_key.encode(),
                entry_json.encode(),
                hashlib.sha256
            ).hexdigest()

            if expected_sig != record["signature"]:
                return False

            # Verify chain
            chain_input = f"{current_hash}{record['signature']}"
            expected_chain_hash = hashlib.sha256(chain_input.encode()).hexdigest()

            if expected_chain_hash != record["chain_hash"]:
                return False

            current_hash = record["chain_hash"]

        return True
```

### 6.2 Log Access and Retention

**Access Control:**
- Only authorized personnel can view audit logs
- Access to logs is itself logged
- Cannot delete logs (append-only)
- Can only expire logs (rotate to archive)

**Retention Policy:**
- Keep all logs for minimum 1 year
- Archive logs older than 90 days
- Cryptographically sign archives
- Quarterly integrity verification

---

## 7. Governance Framework

### 7.1 Policies and Processes

**Essential Governance Documents:**

1. **Agent Deployment Policy**
   - Who can deploy agents
   - Required testing and validation
   - Approval chain for production

2. **Access Control Matrix**
   - Which agents can access which resources
   - What operations are permitted
   - Time windows for access

3. **Incident Response Procedure**
   - Detection and alerting
   - Triage and escalation
   - Remediation steps
   - Post-incident review

4. **Credential Rotation Schedule**
   - Frequency of rotation
   - Grace periods during transition
   - Emergency revocation procedure

### 7.2 Roles and Responsibilities

```python
@dataclass
class SecurityRole:
    name: str
    permissions: Set[str]
    affected_systems: Set[str]
    approval_authority: bool
    examples: List[str]

SECURITY_ROLES = [
    SecurityRole(
        name="Agent Administrator",
        permissions={"deploy_agent", "update_agent", "monitor_agent"},
        affected_systems={"factory", "control_tower"},
        approval_authority=False,
        examples=["Deploy new agent", "Monitor execution"]
    ),
    SecurityRole(
        name="Security Reviewer",
        permissions={"review_decision", "approve_high_risk", "audit_logs"},
        affected_systems={"all"},
        approval_authority=True,
        examples=["Approve financial decisions", "Review security events"]
    ),
    SecurityRole(
        name="Incident Commander",
        permissions={"shutdown_agents", "revoke_credentials", "escalate"},
        affected_systems={"all"},
        approval_authority=True,
        examples=["Trigger emergency shutdown", "Initiate incident response"]
    ),
    SecurityRole(
        name="Audit Officer",
        permissions={"view_logs", "generate_reports", "verify_compliance"},
        affected_systems={"all"},
        approval_authority=False,
        examples=["Audit credential usage", "Verify approval compliance"]
    ),
]
```

---

## 8. Implementation Checklist for Paradise City

### Phase 1: Foundation (Weeks 1-2)

- [ ] **Isolation:** Implement Plan-Then-Execute pattern in all agent spawning
- [ ] **Sandboxing:** Configure Docker containers for agent code execution
- [ ] **Logging:** Set up tamper-resistant audit log infrastructure
- [ ] **Authentication:** Implement JWT validation for inter-agent communication

### Phase 2: Identity and Access (Weeks 3-4)

- [ ] **Vault Setup:** Deploy HashiCorp Vault or local equivalent
- [ ] **Credential Scoping:** Implement JIT credential issuance
- [ ] **Agent Identity:** Assign unique cryptographic identity to each agent spawned
- [ ] **mTLS:** Enable mutual TLS for inter-agent communication

### Phase 3: Defense (Weeks 5-6)

- [ ] **Prompt Injection Detection:** Implement multi-layer defense pipeline
- [ ] **Output Validation:** Add downstream guard agents
- [ ] **Provenance Tracking:** Record data origin and processing chain
- [ ] **Monitoring:** Set up real-time anomaly detection

### Phase 4: Trust and Oversight (Weeks 7-8)

- [ ] **Trust Ladder:** Implement L0-L3 trust system with auto-promotion/demotion
- [ ] **Approval Gates:** Set up risk-based approval routing
- [ ] **Human Oversight:** Integrate approval workflow UI
- [ ] **Emergency Shutdown:** Implement kill-switch mechanism

### Phase 5: Operations (Weeks 9-10)

- [ ] **Credential Rotation:** Automate credential refresh
- [ ] **Incident Response:** Define and practice shutdown procedures
- [ ] **Auditing:** Set up compliance reporting
- [ ] **Training:** Document security practices for team

---

## 9. Key Principles Summary

| Principle | Implementation | Rationale |
|-----------|---|---|
| **Architecture > Behavior** | Use sandboxing and hard constraints rather than trying to control LLM | LLMs can be compromised; architecture provides defense-in-depth |
| **Identity First** | Every agent has cryptographic identity verified by downstream systems | Enable audit and revocation; prevent impersonation |
| **Zero Trust** | Never trust input from any source; always validate and sign | Prompt injection is the primary threat vector |
| **Least Privilege** | Grant JIT credentials scoped to specific task/resource/duration | Minimize blast radius if credential is compromised |
| **Audit Everything** | Cryptographically signed immutable logs of all actions | Post-incident forensics and compliance |
| **Human Oversight** | Risk-based approval for high-stakes decisions | AI systems cannot be fully trusted alone |
| **Fail Secure** | Default to denial; only allow what's explicitly approved | Better to block legitimate action than allow compromise |
| **Continuous Rotation** | Regularly refresh all credentials and agent identities | Reduce impact of past breaches |

---

## 10. References and Sources

### Comprehensive Guides
- [What is AI Agent Security Plan 2026?](https://www.uscsinstitute.org/cybersecurity-insights/blog/what-is-ai-agent-security-plan-2026-threats-and-strategies-explained)
- [AI agents and identity risks: How security will shift in 2026](https://www.cyberark.com/resources/blog/ai-agents-and-identity-risks-how-security-will-shift-in-2026)
- [Agentic AI Security: A Guide to Threats, Risks & Best Practices](https://www.rippling.com/blog/agentic-ai-security)
- [Best practices for AI agent security in 2025](https://www.glean.com/perspectives/best-practices-for-ai-agent-security-in-2025)

### Isolation and Sandboxing
- [The Sandboxed Mind — Principled Isolation Patterns](https://medium.com/@adnanmasood/the-sandboxed-mind-principled-isolation-patterns-for-prompt-injection-resilient-llm-agents-c14f1f5f8495)
- [Architecting Resilient LLM Agents](https://arxiv.org/pdf/2509.08646)
- [Code Sandboxes for LLMs and AI Agents](https://amirmalik.net/2025/03/07/code-sandboxes-for-llm-ai-agents)
- [Fault-Tolerant Sandboxing for AI Coding Agents](https://arxiv.org/abs/2512.12806)

### Prompt Injection Defense
- [A Multi-Agent LLM Defense Pipeline Against Prompt Injection Attacks](https://arxiv.org/html/2509.14285v1)
- [Prompt Infection: LLM-to-LLM Prompt Injection](https://arxiv.org/abs/2410.07283)
- [OWASP LLM01:2025 Prompt Injection](https://genai.owasp.org/llmrisk/llm01-prompt-injection/)

### Authentication and Credentials
- [Securing AI Agents and LLM Workflows Without Secrets](https://aembit.io/blog/securing-ai-agents-without-secrets/)
- [AI Agent Identity Security](https://aembit.io/blog/ai-agent-identity-security/)
- [Secure AI agent authentication using HashiCorp Vault](https://developer.hashicorp.com/validated-patterns/vault/ai-agent-identity-with-hashicorp-vault)
- [Token vault: Secure credential management](https://www.scalekit.com/blog/token-vault-ai-agent-workflows)

### Human-in-the-Loop and Approval
- [Human-in-the-Loop for AI Agents: Best Practices](https://www.permit.io/blog/human-in-the-loop-for-ai-agents-best-practices-frameworks-use-cases-and-demo)
- [Evolving Human-in-the-Loop: Building Trustworthy AI](https://www.seekr.com/blog/human-in-the-loop-in-an-autonomous-future/)
- [Implement human-in-the-loop with Amazon Bedrock Agents](https://aws.amazon.com/blogs/machine-learning/implement-human-in-the-loop-confirmation-with-amazon-bedrock-agents/)

### Federal and Industry Standards
- [Federal Register: Security Considerations for AI Agents](https://www.federalregister.gov/documents/2026/01/08/2026-00206/request-for-information-regarding-security-considerations-for-artificial-intelligence-agents)
- [Best MCP Gateways and AI Agent Security Tools (2026)](https://www.integrate.io/blog/best-mcp-gateways-and-ai-agent-security-tools/)

---

**Document Version:** 1.0
**Last Updated:** January 27, 2026
**Classification:** INTERNAL
