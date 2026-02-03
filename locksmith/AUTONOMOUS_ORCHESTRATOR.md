# Autonomous Financial Security Orchestrator

**Extension to Locksmith/Keysmith Architecture**
**Version**: 1.0
**Created**: 2026-02-03
**Author**: Research Integration
**Status**: Planning

---

## Executive Summary

This document extends the Keysmith architecture with autonomous credential lifecycle management capabilities. It transforms Locksmith from a passive credential storage system into an **active security orchestration engine** that automates rotations, monitors breaches, and enforces compliance.

### Core Value Proposition

> **Autonomous Security Orchestration**: Eliminating the human single-point-of-failure in the credential lifecycle. Traditional managers are passive repositories; this system is an active agent that ensures secrets are never stale, never reused, and never fully known by any single entity.

---

## Architecture Extensions

### Phase 2.5: Autonomous Rotation Module

Insert between Phase 2 (Intelligence) and Phase 3 (HUD).

#### 2.5.1 Rotation Engine

```rust
// locksmith/src/rotation/mod.rs

pub struct RotationEngine {
    scheduler: RotationScheduler,
    circuit_breaker: CircuitBreaker,
    audit: AuditLogger,
}

pub struct RotationPolicy {
    pub provider: String,
    pub interval_days: u32,
    pub strategy: RotationStrategy,
    pub notification_days: Vec<u32>,  // Alert X days before
    pub require_approval: bool,
}

pub enum RotationStrategy {
    /// Automatically rotate via API (Stripe RAKs, Plaid)
    Automatic,
    /// Generate new key locally, update via API
    LocalGenerate,
    /// Notify user to manually rotate
    Manual,
    /// Rotate using OAuth refresh token
    OAuthRefresh,
}
```

#### 2.5.2 Circuit Breaker Integration

```rust
// locksmith/src/rotation/circuit_breaker.rs

use jail::circuit_breaker::breaker::{CircuitBreaker, CircuitState};

pub struct RotationCircuitBreaker {
    breaker: CircuitBreaker,
    failure_rate_threshold: f64,  // e.g., 500% spike
    window_seconds: u64,
}

impl RotationCircuitBreaker {
    /// Check if rotation should proceed
    pub fn should_proceed(&self) -> Result<bool, CircuitBreakerOpen> {
        if self.breaker.is_open() {
            return Err(CircuitBreakerOpen::new("rotation"));
        }

        // Check for anomaly patterns
        if self.detect_anomaly() {
            self.breaker.trip("Anomaly detected: rapid API calls");
            return Err(CircuitBreakerOpen::new("rotation"));
        }

        Ok(true)
    }

    /// Behavioral baselining
    fn detect_anomaly(&self) -> bool {
        let recent_calls = self.get_recent_call_count();
        let baseline = self.get_baseline_call_count();
        (recent_calls as f64 / baseline as f64) > self.failure_rate_threshold
    }
}
```

#### 2.5.3 Provider Rotation Specs

```toml
# ~/.locksmith/providers/stripe.toml
[provider]
name = "Stripe"
type = "api_key"
key_format = "sk_live_*|sk_test_*|rk_live_*|rk_test_*"
docs_url = "https://dashboard.stripe.com/apikeys"

[rotation]
supported = true
strategy = "automatic"  # Stripe supports RAK rotation via API
interval_days = 30
endpoint = "POST /v1/api_keys"  # Restricted API Key creation

[rotation.api]
create_endpoint = "https://api.stripe.com/v1/keys"
revoke_endpoint = "https://api.stripe.com/v1/keys/{key_id}"
auth_header = "Authorization: Bearer {secret_key}"

[circuit_breaker]
failure_threshold = 3
recovery_timeout_seconds = 300

[compliance]
pci_dss = true  # Requirement 8.6.3 (effective March 2025)
rotation_requirement = "30 days for cardholder data systems"
```

```toml
# ~/.locksmith/providers/plaid.toml
[provider]
name = "Plaid"
type = "client_secret"
key_format = "*"
docs_url = "https://dashboard.plaid.com/team/keys"

[rotation]
supported = true
strategy = "automatic"
interval_days = 30
endpoint = "POST /management/secrets/rotate"

[rotation.api]
rotate_endpoint = "https://api.plaid.com/management/secrets/rotate"
auth_header = "PLAID-CLIENT-ID: {client_id}\nPLAID-SECRET: {secret}"

[compliance]
regulation_e = true
note = "Consumer liability implications under § 1005.6"
```

#### 2.5.4 Extended Schema

```sql
-- Add to Phase 2 schema
CREATE TABLE rotation_schedules (
    id TEXT PRIMARY KEY,
    credential_id TEXT NOT NULL,
    policy TEXT NOT NULL,  -- JSON: RotationPolicy
    next_rotation_at INTEGER NOT NULL,
    last_rotation_at INTEGER,
    last_rotation_result TEXT,
    consecutive_failures INTEGER DEFAULT 0,
    paused INTEGER DEFAULT 0,
    paused_reason TEXT,
    FOREIGN KEY (credential_id) REFERENCES credentials(id)
);

CREATE TABLE rotation_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    credential_id TEXT NOT NULL,
    timestamp INTEGER NOT NULL,
    result TEXT NOT NULL,  -- success, failed, skipped, manual
    old_key_fragment TEXT,  -- Last 4 chars for audit trail
    new_key_fragment TEXT,
    rotation_time_ms INTEGER,
    error TEXT,
    approved_by TEXT,  -- Device/agent that approved
    FOREIGN KEY (credential_id) REFERENCES credentials(id)
);

CREATE TABLE circuit_breaker_state (
    id TEXT PRIMARY KEY,
    provider TEXT NOT NULL,
    state TEXT NOT NULL,  -- closed, open, half_open
    failure_count INTEGER DEFAULT 0,
    last_failure_at INTEGER,
    state_changed_at INTEGER NOT NULL,
    total_trips INTEGER DEFAULT 0
);

CREATE INDEX idx_rotation_next ON rotation_schedules(next_rotation_at);
CREATE INDEX idx_rotation_history_cred ON rotation_history(credential_id);
```

---

### Phase 4.5: Trusted Execution Environment (TEE)

#### 4.5.1 AWS Nitro Enclave Integration

For high-security deployments, cryptographic operations can be isolated in TEEs.

```rust
// locksmith/src/tee/nitro.rs

pub struct NitroEnclave {
    enclave_id: String,
    attestation_doc: Vec<u8>,
}

impl NitroEnclave {
    /// Decrypt credential inside enclave
    pub async fn decrypt_in_enclave(&self, encrypted: &[u8]) -> Result<Vec<u8>, TeeError> {
        // Credential never leaves enclave unencrypted
        // Only the operation result is returned
    }

    /// Execute rotation inside enclave
    pub async fn rotate_in_enclave(
        &self,
        credential_id: &str,
        provider_spec: &ProviderSpec
    ) -> Result<RotationResult, TeeError> {
        // Old key decrypted inside enclave
        // New key generated inside enclave
        // API call made from enclave
        // New key encrypted and stored
        // Old key securely wiped
    }
}
```

#### 4.5.2 Control Plane / Data Plane Separation

```
┌─────────────────────────────────────────────────────────────┐
│                     Control Plane (Host)                     │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────────────┐  │
│  │ CLI/HUD     │  │ Scheduler   │  │ Approval Requests   │  │
│  │ (User I/O)  │  │ (Timing)    │  │ (Auth decisions)    │  │
│  └─────────────┘  └─────────────┘  └─────────────────────┘  │
│         │                │                    │              │
│         └────────────────┼────────────────────┘              │
│                          ↓                                   │
│              ┌───────────────────────┐                       │
│              │ Encrypted Commands    │                       │
│              └───────────────────────┘                       │
└──────────────────────────┬──────────────────────────────────┘
                           │ (vsock)
┌──────────────────────────┼──────────────────────────────────┐
│                          ↓                                   │
│              ┌───────────────────────┐                       │
│              │ Nitro Enclave (TEE)   │                       │
│              │ ┌─────────────────┐   │                       │
│              │ │ Decrypt Creds   │   │                       │
│              │ │ Execute Ops     │   │                       │
│              │ │ Re-encrypt      │   │                       │
│              │ └─────────────────┘   │                       │
│              │                       │                       │
│              │ [Attestation Doc]     │                       │
│              └───────────────────────┘                       │
│                     Data Plane                               │
└──────────────────────────────────────────────────────────────┘
```

---

### Break-Glass Recovery Protocol

For handling failures at 2am or loss of primary hardware keys.

#### Recovery Components

```rust
// locksmith/src/recovery/break_glass.rs

pub struct BreakGlassConfig {
    /// Hardware fallback: second YubiKey in physical safe
    pub hardware_fallback: Option<HardwareKeyConfig>,

    /// Multi-signature recovery threshold (e.g., 2 of 3)
    pub threshold: MultiSigThreshold,

    /// Recovery shard holders
    pub recovery_shards: Vec<RecoveryContact>,

    /// Immutable audit log for emergency actions
    pub audit_endpoint: String,
}

pub struct MultiSigThreshold {
    pub required: u8,  // M
    pub total: u8,     // N
}

pub struct RecoveryContact {
    pub name: String,
    pub contact_method: ContactMethod,  // email, phone, signal
    pub public_key: Vec<u8>,  // For shard encryption
    pub role: String,  // "user", "legal_counsel", "trusted_family"
}
```

#### Recovery Flow

```
┌─────────────────────────────────────────────────────────────┐
│                   BREAK-GLASS PROCEDURE                      │
├─────────────────────────────────────────────────────────────┤
│                                                              │
│  1. Emergency Triggered                                      │
│     └─ User initiates via: `ks emergency --break-glass`     │
│                                                              │
│  2. Hardware Fallback Check                                  │
│     └─ Prompt for backup YubiKey (in physical safe)         │
│     └─ If available: Use directly, skip multi-sig           │
│                                                              │
│  3. Multi-Signature Recovery (if no hardware)               │
│     └─ Contact recovery shard holders                       │
│     └─ Collect M of N signatures                            │
│     └─ Reconstruct master key from shards                   │
│                                                              │
│  4. Restore Access                                           │
│     └─ Decrypt vault with recovered key                     │
│     └─ Generate new hardware key enrollment                 │
│     └─ Invalidate old recovery shards                       │
│                                                              │
│  5. Immutable Audit                                          │
│     └─ Log entire procedure to append-only record           │
│     └─ Include: timestamp, method, authorizers              │
│                                                              │
└─────────────────────────────────────────────────────────────┘
```

#### Extended Schema

```sql
CREATE TABLE break_glass_events (
    id TEXT PRIMARY KEY,
    timestamp INTEGER NOT NULL,
    trigger_reason TEXT NOT NULL,
    recovery_method TEXT NOT NULL,  -- hardware_fallback, multi_sig
    authorizers TEXT,  -- JSON array of shard holders who participated
    result TEXT NOT NULL,  -- success, failed, aborted
    audit_hash TEXT NOT NULL,  -- SHA-256 of entire event
    previous_hash TEXT,  -- Chain to previous event
    UNIQUE(audit_hash)
);

CREATE TABLE recovery_shards (
    id TEXT PRIMARY KEY,
    holder_name TEXT NOT NULL,
    holder_contact TEXT NOT NULL,  -- Encrypted
    public_key BLOB NOT NULL,
    shard_index INTEGER NOT NULL,
    created_at INTEGER NOT NULL,
    revoked_at INTEGER,
    UNIQUE(shard_index)
);
```

---

### Compliance Module

#### Regulatory Framework Support

```rust
// locksmith/src/compliance/mod.rs

pub struct ComplianceChecker {
    pub regulation_e: RegulationEConfig,
    pub gdpr: GDPRConfig,
    pub pci_dss: PCIDSSConfig,
}

pub struct RegulationEConfig {
    /// Liability model for unauthorized transfers
    pub liability_acknowledgment: bool,

    /// Bot authorization documentation
    pub agent_authorization_docs: Vec<AuthorizationDoc>,
}

pub struct GDPRConfig {
    /// Purpose limitation: only collect required fields
    pub purpose_limitation_enabled: bool,

    /// Data minimization: minimum required for rotation
    pub data_minimization_enabled: bool,

    /// Retention period in days
    pub audit_retention_days: u32,
}

pub struct PCIDSSConfig {
    /// Requirement 8.6.3: Regular rotation of API credentials
    pub rotation_interval_days: u32,  // 30 days for cardholder data

    /// Systems handling cardholder data
    pub cardholder_data_providers: Vec<String>,
}
```

#### Compliance Reports

```bash
# CLI commands for compliance
ks compliance status              # Show compliance status
ks compliance report --format pdf # Generate compliance report
ks compliance audit --days 90     # Audit log for last 90 days
ks compliance pci-dss            # PCI-DSS specific report
```

---

### Egress Filtering Integration

Connects with Paradise City's Jail network policies.

```rust
// locksmith/src/network/egress.rs

use jail::network::whitelist::{is_allowed, load_whitelist};

pub struct EgressFilter {
    policy: String,  // "minimal", "openclaw", etc.
}

impl EgressFilter {
    /// Check if API call to provider is allowed
    pub fn is_provider_allowed(&self, provider: &ProviderSpec) -> bool {
        for endpoint in &provider.endpoints {
            if !is_allowed(endpoint, &self.policy) {
                return false;
            }
        }
        true
    }

    /// Get allowed providers for current policy
    pub fn allowed_providers(&self) -> Vec<String> {
        let whitelist = load_whitelist(&self.policy);
        // Filter providers based on whitelist
    }
}
```

#### Provider Whitelist Mapping

```toml
# ~/.locksmith/config.toml

[egress]
# Map Locksmith to Jail network policies
policy = "openclaw"  # Default policy for agent operations

# Provider-specific policy overrides
[egress.overrides]
stripe = "development"  # Stripe needs full API access
plaid = "development"
have_i_been_pwned = "research"  # Breach monitoring
```

---

### Breach Monitoring Integration

```rust
// locksmith/src/monitoring/breach.rs

pub struct BreachMonitor {
    hibp_api_key: Option<String>,  // Have I Been Pwned API
    check_interval_hours: u32,
}

impl BreachMonitor {
    /// Check if email/domain has been in a breach
    pub async fn check_breach_status(&self, email: &str) -> BreachResult {
        // Call Have I Been Pwned API
        // Returns list of breaches affecting this email
    }

    /// Alert if credential provider was breached
    pub async fn check_provider_breach(&self, provider: &str) -> Option<BreachAlert> {
        // Check if provider has had recent breach
        // Alert user to rotate credentials
    }
}

pub struct BreachAlert {
    pub provider: String,
    pub breach_date: DateTime<Utc>,
    pub data_compromised: Vec<String>,
    pub recommended_action: String,
}
```

---

## Implementation Roadmap (Updated)

### MVP Focus: API Key Lifecycle Management

| Phase | Timeline | Focus |
|-------|----------|-------|
| 2.5a | Month 2 | Automated Stripe RAK rotation |
| 2.5b | Month 2 | Circuit breaker implementation |
| 2.5c | Month 3 | Plaid secret rotation |
| 2.5d | Month 3 | Have I Been Pwned integration |

### Full Integration

| Phase | Timeline | Focus |
|-------|----------|-------|
| 4.5 | Month 6 | TEE integration (optional, for enterprise) |
| Recovery | Month 4 | Break-glass protocol |
| Compliance | Month 5 | GDPR, PCI-DSS reporting |

---

## Performance and Cost Model

### Serverless Execution

```
┌─────────────────────────────────────────────────────────────┐
│                    COST BREAKDOWN                            │
├─────────────────────────────────────────────────────────────┤
│                                                              │
│  For 20 secrets with monthly rotation:                       │
│                                                              │
│  Lambda invocations:    20 × 12 = 240/year      ~$0.50/year │
│  Secrets Manager:       20 secrets              ~$8/month   │
│  CloudWatch Logs:       Minimal                 ~$1/month   │
│  API calls (HIBP):      20 × 30 = 600/month    ~$5/month   │
│                                                              │
│  ─────────────────────────────────────────────────────────  │
│  Estimated total:                              ~$30-40/month │
│                                                              │
└─────────────────────────────────────────────────────────────┘
```

---

## Threat Model

| Component | Target Threat | Defense Mechanism |
|-----------|---------------|-------------------|
| User Access | Phishing, Session Hijacking | Hardware-backed WebAuthn (YubiKey) |
| Execution Environment | Rogue Cloud Admin, Host OS Compromise | AWS Nitro Enclaves with attestation |
| Bot Logic | Prompt Injection, Logic Errors | Circuit Breakers + Egress Filtering |
| Data Breach | Server-side Database Leak | Zero-knowledge architecture (Argon2id KDF) |
| Credential Misuse | Unauthorized agent actions | Paradise City Jail isolation policies |

---

## Legal Considerations

### US Regulation E (§ 1005.6)

Consumer liability for unauthorized electronic fund transfers is limited ($50–$500) based on timely reporting. However:

> Providing credentials to an automated bot may be legally interpreted as "terminating the authority given by the consumer to another person," potentially shifting liability from the bank to the user if the bot is considered an authorized agent that exceeded its scope.

**Mitigation:**
- Clear documentation of bot authorization scope
- Audit trail of all bot actions
- Circuit breakers to prevent runaway operations
- Break-glass protocol for emergency revocation

### PCI-DSS v4.0 (Requirement 8.6.3)

Effective March 2025: Regular rotation of API credentials for any system handling cardholder data.

**Implementation:**
- 30-day automatic rotation for Stripe, payment processors
- Compliance reporting via `ks compliance pci-dss`

---

## Integration Points

### With Paradise City Buildings

| Building | Integration |
|----------|-------------|
| **Jail** | Egress filtering via network policies |
| **Control Tower** | Approval flows for sensitive rotations |
| **Factory** | Agent credential provisioning |
| **Postal** | Alert delivery for breach notifications |
| **Street Sweeper** | Health checks for credential status |

### CLI Extensions

```bash
# Rotation commands
ks rotate <provider>              # Trigger immediate rotation
ks rotate --schedule              # Show rotation schedule
ks rotate --pause <provider>      # Pause automatic rotation
ks rotate --resume <provider>     # Resume automatic rotation

# Compliance commands
ks compliance status              # Show compliance status
ks compliance report              # Generate compliance report

# Breach monitoring
ks breach check                   # Check all credentials
ks breach subscribe <email>       # Subscribe to breach alerts

# Break-glass
ks emergency --break-glass        # Initiate recovery procedure
ks recovery --setup               # Configure recovery shards
```

---

## Success Criteria

### Phase 2.5 (Autonomous Rotation)
- [ ] Stripe RAK rotation works automatically
- [ ] Circuit breaker prevents runaway API calls
- [ ] 30-day rotation enforced for PCI-DSS compliance
- [ ] Have I Been Pwned integration alerts on breaches

### Phase 4.5 (TEE - Optional)
- [ ] Nitro Enclave attestation validates
- [ ] Credentials never leave enclave unencrypted
- [ ] Control plane / data plane separation enforced

### Recovery
- [ ] Break-glass procedure documented and tested
- [ ] Multi-sig recovery works with 2-of-3 threshold
- [ ] Audit log captures all emergency actions

---

## References

1. Password Managers: Security, Risks, and Forensic Implications | ElcomSoft blog
2. API keys | Stripe Documentation
3. Development of a secure, role-based password manager - NTNU
4. Have I Been Pwned Integrations
5. OWASP Top 10 for LLM Applications (2025)

---

*Last Updated: 2026-02-03*
*Integration with: Paradise City v3, Jail Isolation Policies*
