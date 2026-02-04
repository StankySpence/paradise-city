# Autonomous Financial Security Orchestrator - Implementation Spec

**Version**: 1.0
**Created**: 2026-02-03
**Status**: Specification Complete
**Target Integration**: Locksmith/Keysmith Phase 2.5

---

## 1. Overview

### 1.1 Purpose

Transform Locksmith from a passive credential vault into an active security orchestration engine that:
- Automates credential lifecycle (rotation, monitoring, revocation)
- Implements circuit breaker patterns to prevent cascading failures
- Enforces compliance requirements (PCI-DSS, GDPR, Regulation E)
- Integrates with Paradise City's Jail for egress filtering

### 1.2 Scope

| In Scope | Out of Scope |
|----------|--------------|
| API key rotation (Stripe, Plaid, etc.) | OAuth flow automation (Phase 3) |
| Circuit breaker for API calls | TEE/Nitro Enclave (Phase 4.5) |
| Breach monitoring (HIBP) | Multi-device sync (Phase 5) |
| Break-glass recovery | Browser extension (Phase 6) |
| Compliance reporting | Team/workspace sharing |
| Jail egress integration | Mobile app |

### 1.3 Dependencies

| Dependency | Version | Purpose |
|------------|---------|---------|
| Locksmith Core | Phase 1 | Vault, crypto, keychain |
| Locksmith Intelligence | Phase 2 | Provider specs, health checks |
| Paradise City Jail | v3 | Egress filtering via whitelist.py |
| `reqwest` | ^0.11 | HTTP client for API calls |
| `tokio` | ^1.0 | Async runtime |
| `cron` | ^0.12 | Schedule parsing |
| `sha2` | ^0.10 | Hash chains for audit |

---

## 2. Architecture

### 2.1 Module Structure

```
locksmith/src/
├── rotation/
│   ├── mod.rs              # Module exports
│   ├── engine.rs           # RotationEngine main logic
│   ├── scheduler.rs        # Cron-based scheduling
│   ├── circuit_breaker.rs  # Circuit breaker implementation
│   ├── strategies/
│   │   ├── mod.rs
│   │   ├── automatic.rs    # API-based rotation
│   │   ├── local.rs        # Local key generation
│   │   ├── oauth.rs        # OAuth refresh
│   │   └── manual.rs       # Manual notification
│   └── providers/
│       ├── mod.rs
│       ├── stripe.rs       # Stripe RAK rotation
│       └── plaid.rs        # Plaid secret rotation
├── compliance/
│   ├── mod.rs
│   ├── pci_dss.rs          # PCI-DSS v4.0 checks
│   ├── gdpr.rs             # GDPR data handling
│   ├── regulation_e.rs     # Reg E documentation
│   └── reports.rs          # Report generation
├── monitoring/
│   ├── mod.rs
│   ├── breach.rs           # HIBP integration
│   └── alerts.rs           # Alert routing
├── recovery/
│   ├── mod.rs
│   ├── break_glass.rs      # Emergency recovery
│   ├── shards.rs           # Shamir secret sharing
│   └── audit_chain.rs      # Immutable audit log
└── network/
    ├── mod.rs
    └── egress.rs           # Jail integration
```

### 2.2 Data Flow

```
                                    ┌─────────────────┐
                                    │   CLI / HUD     │
                                    └────────┬────────┘
                                             │
         ┌───────────────────────────────────┼───────────────────────────────────┐
         │                                   │                                   │
         ▼                                   ▼                                   ▼
┌─────────────────┐              ┌─────────────────┐              ┌─────────────────┐
│  RotationEngine │              │ BreachMonitor   │              │ ComplianceChecker│
│                 │              │                 │              │                 │
│ - scheduler     │              │ - HIBP API      │              │ - PCI-DSS       │
│ - circuit_break │              │ - Provider DB   │              │ - GDPR          │
│ - strategies    │              │ - Alert queue   │              │ - Reports       │
└────────┬────────┘              └────────┬────────┘              └────────┬────────┘
         │                                │                                │
         └────────────────────────────────┼────────────────────────────────┘
                                          │
                                          ▼
                              ┌─────────────────────┐
                              │   EgressFilter      │
                              │  (Jail Integration) │
                              └──────────┬──────────┘
                                         │
                                         ▼
                              ┌─────────────────────┐
                              │ Provider API Calls  │
                              │ (Stripe, Plaid...)  │
                              └─────────────────────┘
```

---

## 3. Rotation Engine

### 3.1 Core Types

```rust
// rotation/mod.rs

use chrono::{DateTime, Utc};
use serde::{Deserialize, Serialize};

/// Configuration for a credential rotation policy
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct RotationPolicy {
    /// Unique identifier
    pub id: String,

    /// Credential ID to rotate
    pub credential_id: String,

    /// Provider name (e.g., "stripe", "plaid")
    pub provider: String,

    /// Rotation interval in days
    pub interval_days: u32,

    /// Rotation strategy
    pub strategy: RotationStrategy,

    /// Days before expiry to send alerts
    pub notification_days: Vec<u32>,

    /// Whether human approval is required
    pub require_approval: bool,

    /// Cron expression for scheduling (optional)
    pub cron_expression: Option<String>,

    /// Is this policy enabled?
    pub enabled: bool,
}

/// Strategy for rotating credentials
#[derive(Debug, Clone, Serialize, Deserialize)]
pub enum RotationStrategy {
    /// Rotate via provider API (Stripe RAKs)
    Automatic {
        create_endpoint: String,
        revoke_endpoint: Option<String>,
    },

    /// Generate key locally, update via API
    LocalGenerate {
        key_format: String,
        update_endpoint: String,
    },

    /// Use OAuth refresh token
    OAuthRefresh {
        token_endpoint: String,
        client_id: String,
    },

    /// Manual rotation - just notify user
    Manual {
        docs_url: String,
    },
}

/// Result of a rotation attempt
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct RotationResult {
    pub credential_id: String,
    pub timestamp: DateTime<Utc>,
    pub success: bool,
    pub old_key_fragment: Option<String>,  // Last 4 chars
    pub new_key_fragment: Option<String>,  // Last 4 chars
    pub duration_ms: u64,
    pub error: Option<String>,
    pub approved_by: Option<String>,
}

/// Rotation schedule state
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct RotationSchedule {
    pub id: String,
    pub credential_id: String,
    pub policy_id: String,
    pub next_rotation: DateTime<Utc>,
    pub last_rotation: Option<DateTime<Utc>>,
    pub last_result: Option<RotationResult>,
    pub consecutive_failures: u32,
    pub paused: bool,
    pub paused_reason: Option<String>,
}
```

### 3.2 Rotation Engine Implementation

```rust
// rotation/engine.rs

use crate::vault::Vault;
use crate::rotation::{RotationPolicy, RotationResult, RotationSchedule, RotationStrategy};
use crate::rotation::circuit_breaker::RotationCircuitBreaker;
use crate::network::egress::EgressFilter;
use crate::audit::AuditLogger;

use tokio::sync::mpsc;
use std::collections::HashMap;

pub struct RotationEngine {
    vault: Vault,
    schedules: HashMap<String, RotationSchedule>,
    circuit_breakers: HashMap<String, RotationCircuitBreaker>,
    egress_filter: EgressFilter,
    audit: AuditLogger,
    approval_tx: mpsc::Sender<ApprovalRequest>,
}

impl RotationEngine {
    pub fn new(
        vault: Vault,
        egress_filter: EgressFilter,
        audit: AuditLogger,
        approval_tx: mpsc::Sender<ApprovalRequest>,
    ) -> Self {
        Self {
            vault,
            schedules: HashMap::new(),
            circuit_breakers: HashMap::new(),
            egress_filter,
            audit,
            approval_tx,
        }
    }

    /// Load all rotation schedules from database
    pub async fn load_schedules(&mut self) -> Result<(), RotationError> {
        let schedules = self.vault.db.get_all_rotation_schedules()?;
        for schedule in schedules {
            self.schedules.insert(schedule.credential_id.clone(), schedule);
        }
        Ok(())
    }

    /// Add a new rotation policy
    pub async fn add_policy(&mut self, policy: RotationPolicy) -> Result<(), RotationError> {
        // Validate policy
        self.validate_policy(&policy)?;

        // Check egress is allowed
        if !self.egress_filter.is_provider_allowed(&policy.provider) {
            return Err(RotationError::EgressBlocked(policy.provider.clone()));
        }

        // Create schedule
        let schedule = RotationSchedule {
            id: uuid::Uuid::new_v4().to_string(),
            credential_id: policy.credential_id.clone(),
            policy_id: policy.id.clone(),
            next_rotation: self.calculate_next_rotation(&policy),
            last_rotation: None,
            last_result: None,
            consecutive_failures: 0,
            paused: false,
            paused_reason: None,
        };

        // Create circuit breaker
        let breaker = RotationCircuitBreaker::new(
            &policy.provider,
            3,   // failure threshold
            300, // recovery timeout seconds
        );

        // Store
        self.vault.db.save_rotation_schedule(&schedule)?;
        self.vault.db.save_rotation_policy(&policy)?;
        self.schedules.insert(schedule.credential_id.clone(), schedule);
        self.circuit_breakers.insert(policy.provider.clone(), breaker);

        // Audit
        self.audit.log(AuditEvent::RotationPolicyAdded {
            credential_id: policy.credential_id,
            provider: policy.provider,
            interval_days: policy.interval_days,
        });

        Ok(())
    }

    /// Execute pending rotations
    pub async fn tick(&mut self) -> Result<Vec<RotationResult>, RotationError> {
        let now = Utc::now();
        let mut results = Vec::new();

        for (cred_id, schedule) in &mut self.schedules {
            if schedule.paused {
                continue;
            }

            if schedule.next_rotation <= now {
                let result = self.execute_rotation(cred_id).await;
                results.push(result);
            }
        }

        Ok(results)
    }

    /// Execute rotation for a single credential
    pub async fn execute_rotation(&mut self, credential_id: &str) -> RotationResult {
        let start = std::time::Instant::now();
        let timestamp = Utc::now();

        // Get policy and schedule
        let schedule = match self.schedules.get(credential_id) {
            Some(s) => s.clone(),
            None => {
                return RotationResult {
                    credential_id: credential_id.to_string(),
                    timestamp,
                    success: false,
                    old_key_fragment: None,
                    new_key_fragment: None,
                    duration_ms: start.elapsed().as_millis() as u64,
                    error: Some("Schedule not found".to_string()),
                    approved_by: None,
                };
            }
        };

        let policy = match self.vault.db.get_rotation_policy(&schedule.policy_id) {
            Ok(p) => p,
            Err(e) => {
                return RotationResult {
                    credential_id: credential_id.to_string(),
                    timestamp,
                    success: false,
                    old_key_fragment: None,
                    new_key_fragment: None,
                    duration_ms: start.elapsed().as_millis() as u64,
                    error: Some(format!("Policy not found: {}", e)),
                    approved_by: None,
                };
            }
        };

        // Check circuit breaker
        let breaker = self.circuit_breakers.get_mut(&policy.provider);
        if let Some(b) = breaker {
            if !b.should_proceed() {
                return RotationResult {
                    credential_id: credential_id.to_string(),
                    timestamp,
                    success: false,
                    old_key_fragment: None,
                    new_key_fragment: None,
                    duration_ms: start.elapsed().as_millis() as u64,
                    error: Some("Circuit breaker open".to_string()),
                    approved_by: None,
                };
            }
        }

        // Request approval if required
        let approved_by = if policy.require_approval {
            match self.request_approval(&policy).await {
                Ok(approver) => Some(approver),
                Err(e) => {
                    return RotationResult {
                        credential_id: credential_id.to_string(),
                        timestamp,
                        success: false,
                        old_key_fragment: None,
                        new_key_fragment: None,
                        duration_ms: start.elapsed().as_millis() as u64,
                        error: Some(format!("Approval denied: {}", e)),
                        approved_by: None,
                    };
                }
            }
        } else {
            None
        };

        // Execute rotation based on strategy
        let result = match &policy.strategy {
            RotationStrategy::Automatic { create_endpoint, revoke_endpoint } => {
                self.rotate_automatic(
                    credential_id,
                    &policy.provider,
                    create_endpoint,
                    revoke_endpoint.as_deref(),
                ).await
            }
            RotationStrategy::LocalGenerate { key_format, update_endpoint } => {
                self.rotate_local_generate(
                    credential_id,
                    &policy.provider,
                    key_format,
                    update_endpoint,
                ).await
            }
            RotationStrategy::OAuthRefresh { token_endpoint, client_id } => {
                self.rotate_oauth_refresh(
                    credential_id,
                    token_endpoint,
                    client_id,
                ).await
            }
            RotationStrategy::Manual { docs_url } => {
                // Just notify, don't actually rotate
                self.notify_manual_rotation(credential_id, docs_url).await;
                Ok((None, None))
            }
        };

        // Build result
        let (old_frag, new_frag, error) = match result {
            Ok((old, new)) => (old, new, None),
            Err(e) => {
                // Record failure in circuit breaker
                if let Some(b) = self.circuit_breakers.get_mut(&policy.provider) {
                    b.record_failure();
                }
                (None, None, Some(e.to_string()))
            }
        };

        let success = error.is_none();
        let duration_ms = start.elapsed().as_millis() as u64;

        // Update schedule
        let schedule = self.schedules.get_mut(credential_id).unwrap();
        if success {
            schedule.next_rotation = self.calculate_next_rotation(&policy);
            schedule.consecutive_failures = 0;
            if let Some(b) = self.circuit_breakers.get_mut(&policy.provider) {
                b.record_success();
            }
        } else {
            schedule.consecutive_failures += 1;
            // Exponential backoff for next attempt
            let backoff_hours = 2u64.pow(schedule.consecutive_failures.min(5));
            schedule.next_rotation = Utc::now() + chrono::Duration::hours(backoff_hours as i64);
        }
        schedule.last_rotation = Some(timestamp);

        let result = RotationResult {
            credential_id: credential_id.to_string(),
            timestamp,
            success,
            old_key_fragment: old_frag,
            new_key_fragment: new_frag,
            duration_ms,
            error,
            approved_by,
        };

        schedule.last_result = Some(result.clone());
        self.vault.db.save_rotation_schedule(schedule).unwrap();

        // Audit
        self.audit.log(AuditEvent::RotationExecuted {
            credential_id: credential_id.to_string(),
            success,
            duration_ms,
        });

        result
    }

    /// Automatic rotation via provider API
    async fn rotate_automatic(
        &mut self,
        credential_id: &str,
        provider: &str,
        create_endpoint: &str,
        revoke_endpoint: Option<&str>,
    ) -> Result<(Option<String>, Option<String>), RotationError> {
        // Get current credential
        let current = self.vault.get_credential(credential_id)?;
        let old_fragment = current.value.chars().rev().take(4).collect::<String>()
            .chars().rev().collect();

        // Call create endpoint to get new key
        let client = reqwest::Client::new();
        let resp = client
            .post(create_endpoint)
            .header("Authorization", format!("Bearer {}", current.value))
            .send()
            .await
            .map_err(|e| RotationError::ApiError(e.to_string()))?;

        if !resp.status().is_success() {
            return Err(RotationError::ApiError(
                format!("Create failed: {}", resp.status())
            ));
        }

        let new_key: serde_json::Value = resp.json().await
            .map_err(|e| RotationError::ApiError(e.to_string()))?;

        let new_value = new_key["secret"]
            .as_str()
            .or_else(|| new_key["api_key"].as_str())
            .or_else(|| new_key["key"].as_str())
            .ok_or_else(|| RotationError::ApiError("No key in response".to_string()))?;

        let new_fragment = new_value.chars().rev().take(4).collect::<String>()
            .chars().rev().collect();

        // Update vault with new credential
        self.vault.set_credential(credential_id, new_value)?;

        // Revoke old key if endpoint provided
        if let Some(revoke_url) = revoke_endpoint {
            // Best effort - don't fail rotation if revoke fails
            let _ = client
                .delete(revoke_url)
                .header("Authorization", format!("Bearer {}", current.value))
                .send()
                .await;
        }

        Ok((Some(old_fragment), Some(new_fragment)))
    }

    /// Generate key locally, update via API
    async fn rotate_local_generate(
        &mut self,
        credential_id: &str,
        provider: &str,
        key_format: &str,
        update_endpoint: &str,
    ) -> Result<(Option<String>, Option<String>), RotationError> {
        // Get current credential
        let current = self.vault.get_credential(credential_id)?;
        let old_fragment = current.value.chars().rev().take(4).collect::<String>()
            .chars().rev().collect();

        // Generate new key based on format
        let new_value = self.generate_key(key_format)?;
        let new_fragment = new_value.chars().rev().take(4).collect::<String>()
            .chars().rev().collect();

        // Update via API
        let client = reqwest::Client::new();
        let resp = client
            .post(update_endpoint)
            .header("Authorization", format!("Bearer {}", current.value))
            .json(&serde_json::json!({
                "new_key": new_value
            }))
            .send()
            .await
            .map_err(|e| RotationError::ApiError(e.to_string()))?;

        if !resp.status().is_success() {
            return Err(RotationError::ApiError(
                format!("Update failed: {}", resp.status())
            ));
        }

        // Update vault
        self.vault.set_credential(credential_id, &new_value)?;

        Ok((Some(old_fragment), Some(new_fragment)))
    }

    /// OAuth refresh token rotation
    async fn rotate_oauth_refresh(
        &mut self,
        credential_id: &str,
        token_endpoint: &str,
        client_id: &str,
    ) -> Result<(Option<String>, Option<String>), RotationError> {
        let current = self.vault.get_credential(credential_id)?;

        let client = reqwest::Client::new();
        let resp = client
            .post(token_endpoint)
            .form(&[
                ("grant_type", "refresh_token"),
                ("refresh_token", &current.value),
                ("client_id", client_id),
            ])
            .send()
            .await
            .map_err(|e| RotationError::ApiError(e.to_string()))?;

        if !resp.status().is_success() {
            return Err(RotationError::ApiError(
                format!("Refresh failed: {}", resp.status())
            ));
        }

        let token_resp: serde_json::Value = resp.json().await
            .map_err(|e| RotationError::ApiError(e.to_string()))?;

        let new_refresh = token_resp["refresh_token"]
            .as_str()
            .ok_or_else(|| RotationError::ApiError("No refresh_token in response".to_string()))?;

        let old_fragment = current.value.chars().rev().take(4).collect::<String>()
            .chars().rev().collect();
        let new_fragment = new_refresh.chars().rev().take(4).collect::<String>()
            .chars().rev().collect();

        self.vault.set_credential(credential_id, new_refresh)?;

        Ok((Some(old_fragment), Some(new_fragment)))
    }

    fn calculate_next_rotation(&self, policy: &RotationPolicy) -> DateTime<Utc> {
        Utc::now() + chrono::Duration::days(policy.interval_days as i64)
    }

    fn validate_policy(&self, policy: &RotationPolicy) -> Result<(), RotationError> {
        if policy.interval_days == 0 {
            return Err(RotationError::InvalidPolicy("interval_days must be > 0".into()));
        }
        Ok(())
    }

    fn generate_key(&self, format: &str) -> Result<String, RotationError> {
        use rand::Rng;
        let mut rng = rand::thread_rng();

        // Parse format string (e.g., "sk_live_*" where * is 24 random chars)
        if format.contains('*') {
            let prefix = format.split('*').next().unwrap_or("");
            let random: String = (0..24)
                .map(|_| {
                    let idx = rng.gen_range(0..62);
                    let chars = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789";
                    chars.chars().nth(idx).unwrap()
                })
                .collect();
            Ok(format!("{}{}", prefix, random))
        } else {
            // Default: 32 random alphanumeric
            let random: String = (0..32)
                .map(|_| {
                    let idx = rng.gen_range(0..62);
                    let chars = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789";
                    chars.chars().nth(idx).unwrap()
                })
                .collect();
            Ok(random)
        }
    }

    async fn request_approval(&self, policy: &RotationPolicy) -> Result<String, RotationError> {
        // Send approval request to channel
        let (response_tx, mut response_rx) = tokio::sync::oneshot::channel();

        self.approval_tx
            .send(ApprovalRequest {
                action: format!("rotate:{}", policy.provider),
                credential_id: policy.credential_id.clone(),
                required_tier: "gold".to_string(),
                response_tx,
            })
            .await
            .map_err(|_| RotationError::ApprovalError("Channel closed".into()))?;

        // Wait for approval (with timeout)
        match tokio::time::timeout(
            tokio::time::Duration::from_secs(300),
            response_rx
        ).await {
            Ok(Ok(approver)) => Ok(approver),
            Ok(Err(_)) => Err(RotationError::ApprovalError("Denied".into())),
            Err(_) => Err(RotationError::ApprovalError("Timeout".into())),
        }
    }

    async fn notify_manual_rotation(&self, credential_id: &str, docs_url: &str) {
        // Send notification via Postal
        tracing::info!(
            "Manual rotation required for {}: {}",
            credential_id,
            docs_url
        );
    }
}

#[derive(Debug, thiserror::Error)]
pub enum RotationError {
    #[error("Vault error: {0}")]
    VaultError(#[from] crate::vault::VaultError),

    #[error("API error: {0}")]
    ApiError(String),

    #[error("Invalid policy: {0}")]
    InvalidPolicy(String),

    #[error("Egress blocked for provider: {0}")]
    EgressBlocked(String),

    #[error("Approval error: {0}")]
    ApprovalError(String),

    #[error("Circuit breaker open")]
    CircuitBreakerOpen,
}

pub struct ApprovalRequest {
    pub action: String,
    pub credential_id: String,
    pub required_tier: String,
    pub response_tx: tokio::sync::oneshot::Sender<String>,
}
```

### 3.3 Circuit Breaker Implementation

```rust
// rotation/circuit_breaker.rs

use chrono::{DateTime, Utc};
use std::time::Duration;

#[derive(Debug, Clone, Copy, PartialEq)]
pub enum CircuitState {
    Closed,
    Open,
    HalfOpen,
}

pub struct RotationCircuitBreaker {
    provider: String,
    state: CircuitState,
    failure_count: u32,
    success_count: u32,
    failure_threshold: u32,
    success_threshold: u32,
    recovery_timeout: Duration,
    last_failure: Option<DateTime<Utc>>,
    state_changed_at: DateTime<Utc>,
    total_trips: u32,
}

impl RotationCircuitBreaker {
    pub fn new(
        provider: &str,
        failure_threshold: u32,
        recovery_timeout_seconds: u64,
    ) -> Self {
        Self {
            provider: provider.to_string(),
            state: CircuitState::Closed,
            failure_count: 0,
            success_count: 0,
            failure_threshold,
            success_threshold: 2,
            recovery_timeout: Duration::from_secs(recovery_timeout_seconds),
            last_failure: None,
            state_changed_at: Utc::now(),
            total_trips: 0,
        }
    }

    pub fn should_proceed(&mut self) -> bool {
        self.check_state_transition();

        match self.state {
            CircuitState::Closed => true,
            CircuitState::HalfOpen => true,
            CircuitState::Open => false,
        }
    }

    pub fn record_success(&mut self) {
        match self.state {
            CircuitState::Closed => {
                self.failure_count = 0;
            }
            CircuitState::HalfOpen => {
                self.success_count += 1;
                if self.success_count >= self.success_threshold {
                    self.transition_to(CircuitState::Closed);
                    self.failure_count = 0;
                    self.success_count = 0;
                }
            }
            CircuitState::Open => {
                // Shouldn't happen, but reset if it does
                self.transition_to(CircuitState::HalfOpen);
            }
        }
    }

    pub fn record_failure(&mut self) {
        self.last_failure = Some(Utc::now());

        match self.state {
            CircuitState::Closed => {
                self.failure_count += 1;
                if self.failure_count >= self.failure_threshold {
                    self.trip("Failure threshold exceeded");
                }
            }
            CircuitState::HalfOpen => {
                // Any failure in half-open reopens the circuit
                self.trip("Failure in half-open state");
            }
            CircuitState::Open => {
                // Already open, just record
            }
        }
    }

    pub fn trip(&mut self, reason: &str) {
        tracing::warn!(
            "Circuit breaker tripped for {}: {}",
            self.provider,
            reason
        );
        self.transition_to(CircuitState::Open);
        self.total_trips += 1;
    }

    pub fn reset(&mut self) {
        tracing::info!("Circuit breaker reset for {}", self.provider);
        self.transition_to(CircuitState::Closed);
        self.failure_count = 0;
        self.success_count = 0;
    }

    fn check_state_transition(&mut self) {
        if self.state == CircuitState::Open {
            let elapsed = Utc::now()
                .signed_duration_since(self.state_changed_at)
                .to_std()
                .unwrap_or(Duration::ZERO);

            if elapsed >= self.recovery_timeout {
                tracing::info!(
                    "Circuit breaker for {} transitioning to half-open",
                    self.provider
                );
                self.transition_to(CircuitState::HalfOpen);
                self.success_count = 0;
            }
        }
    }

    fn transition_to(&mut self, new_state: CircuitState) {
        self.state = new_state;
        self.state_changed_at = Utc::now();
    }

    pub fn state(&self) -> CircuitState {
        self.state
    }

    pub fn stats(&self) -> CircuitBreakerStats {
        CircuitBreakerStats {
            provider: self.provider.clone(),
            state: self.state,
            failure_count: self.failure_count,
            total_trips: self.total_trips,
            last_failure: self.last_failure,
            state_changed_at: self.state_changed_at,
        }
    }
}

#[derive(Debug)]
pub struct CircuitBreakerStats {
    pub provider: String,
    pub state: CircuitState,
    pub failure_count: u32,
    pub total_trips: u32,
    pub last_failure: Option<DateTime<Utc>>,
    pub state_changed_at: DateTime<Utc>,
}
```

---

## 4. Provider Implementations

### 4.1 Stripe Provider

```rust
// rotation/providers/stripe.rs

use super::*;

pub struct StripeRotator {
    api_key: String,
    api_base: String,
}

impl StripeRotator {
    pub fn new(api_key: &str) -> Self {
        Self {
            api_key: api_key.to_string(),
            api_base: "https://api.stripe.com/v1".to_string(),
        }
    }

    /// Create a new Restricted API Key
    pub async fn create_restricted_key(
        &self,
        name: &str,
        permissions: &[StripePermission],
    ) -> Result<StripeApiKey, StripeError> {
        let client = reqwest::Client::new();

        let permissions_json: Vec<_> = permissions
            .iter()
            .map(|p| serde_json::json!({
                "resource": p.resource,
                "action": p.action
            }))
            .collect();

        let resp = client
            .post(&format!("{}/keys", self.api_base))
            .bearer_auth(&self.api_key)
            .form(&[
                ("name", name),
                ("permissions", &serde_json::to_string(&permissions_json)?),
            ])
            .send()
            .await?;

        if !resp.status().is_success() {
            let error: serde_json::Value = resp.json().await?;
            return Err(StripeError::ApiError(error["error"]["message"]
                .as_str()
                .unwrap_or("Unknown error")
                .to_string()));
        }

        let key: StripeApiKey = resp.json().await?;
        Ok(key)
    }

    /// Revoke an existing API key
    pub async fn revoke_key(&self, key_id: &str) -> Result<(), StripeError> {
        let client = reqwest::Client::new();

        let resp = client
            .delete(&format!("{}/keys/{}", self.api_base, key_id))
            .bearer_auth(&self.api_key)
            .send()
            .await?;

        if !resp.status().is_success() {
            let error: serde_json::Value = resp.json().await?;
            return Err(StripeError::ApiError(error["error"]["message"]
                .as_str()
                .unwrap_or("Unknown error")
                .to_string()));
        }

        Ok(())
    }

    /// Rotate by creating new key and revoking old
    pub async fn rotate(
        &self,
        old_key_id: &str,
        name: &str,
        permissions: &[StripePermission],
    ) -> Result<StripeApiKey, StripeError> {
        // Create new key first
        let new_key = self.create_restricted_key(name, permissions).await?;

        // Then revoke old key
        // Best effort - don't fail if revoke fails
        if let Err(e) = self.revoke_key(old_key_id).await {
            tracing::warn!("Failed to revoke old Stripe key {}: {}", old_key_id, e);
        }

        Ok(new_key)
    }
}

#[derive(Debug, Clone, serde::Deserialize)]
pub struct StripeApiKey {
    pub id: String,
    pub secret: String,
    pub name: String,
    pub created: i64,
    pub livemode: bool,
}

#[derive(Debug, Clone)]
pub struct StripePermission {
    pub resource: String,  // e.g., "charges"
    pub action: String,    // e.g., "read", "write"
}

#[derive(Debug, thiserror::Error)]
pub enum StripeError {
    #[error("API error: {0}")]
    ApiError(String),

    #[error("HTTP error: {0}")]
    HttpError(#[from] reqwest::Error),

    #[error("JSON error: {0}")]
    JsonError(#[from] serde_json::Error),
}
```

### 4.2 Plaid Provider

```rust
// rotation/providers/plaid.rs

use super::*;

pub struct PlaidRotator {
    client_id: String,
    secret: String,
    environment: PlaidEnvironment,
}

#[derive(Debug, Clone, Copy)]
pub enum PlaidEnvironment {
    Sandbox,
    Development,
    Production,
}

impl PlaidEnvironment {
    fn base_url(&self) -> &str {
        match self {
            Self::Sandbox => "https://sandbox.plaid.com",
            Self::Development => "https://development.plaid.com",
            Self::Production => "https://production.plaid.com",
        }
    }
}

impl PlaidRotator {
    pub fn new(client_id: &str, secret: &str, env: PlaidEnvironment) -> Self {
        Self {
            client_id: client_id.to_string(),
            secret: secret.to_string(),
            environment: env,
        }
    }

    /// Rotate the client secret
    pub async fn rotate_secret(&self) -> Result<String, PlaidError> {
        let client = reqwest::Client::new();

        let resp = client
            .post(&format!(
                "{}/management/secrets/rotate",
                self.environment.base_url()
            ))
            .header("PLAID-CLIENT-ID", &self.client_id)
            .header("PLAID-SECRET", &self.secret)
            .json(&serde_json::json!({}))
            .send()
            .await?;

        if !resp.status().is_success() {
            let error: serde_json::Value = resp.json().await?;
            return Err(PlaidError::ApiError(error["error_message"]
                .as_str()
                .unwrap_or("Unknown error")
                .to_string()));
        }

        let result: PlaidSecretRotateResponse = resp.json().await?;
        Ok(result.new_secret)
    }
}

#[derive(Debug, serde::Deserialize)]
struct PlaidSecretRotateResponse {
    new_secret: String,
}

#[derive(Debug, thiserror::Error)]
pub enum PlaidError {
    #[error("API error: {0}")]
    ApiError(String),

    #[error("HTTP error: {0}")]
    HttpError(#[from] reqwest::Error),
}
```

---

## 5. Compliance Module

### 5.1 PCI-DSS Compliance

```rust
// compliance/pci_dss.rs

use chrono::{DateTime, Utc};
use serde::{Deserialize, Serialize};

/// PCI-DSS v4.0 Requirement 8.6.3 compliance checker
pub struct PCIDSSChecker {
    /// Providers that handle cardholder data
    cardholder_data_providers: Vec<String>,

    /// Required rotation interval (days)
    rotation_interval_days: u32,
}

impl PCIDSSChecker {
    pub fn new() -> Self {
        Self {
            cardholder_data_providers: vec![
                "stripe".to_string(),
                "square".to_string(),
                "adyen".to_string(),
                "braintree".to_string(),
            ],
            rotation_interval_days: 30,  // Requirement 8.6.3
        }
    }

    /// Check if all cardholder data credentials are compliant
    pub fn check_compliance(
        &self,
        schedules: &[RotationSchedule],
    ) -> PCIDSSComplianceReport {
        let mut findings = Vec::new();
        let mut compliant_count = 0;
        let mut non_compliant_count = 0;

        for schedule in schedules {
            if !self.is_cardholder_data_provider(&schedule.credential_id) {
                continue;
            }

            let last_rotation = schedule.last_rotation.unwrap_or(Utc::now() - chrono::Duration::days(365));
            let days_since_rotation = (Utc::now() - last_rotation).num_days();

            if days_since_rotation > self.rotation_interval_days as i64 {
                findings.push(ComplianceFinding {
                    credential_id: schedule.credential_id.clone(),
                    requirement: "8.6.3".to_string(),
                    severity: Severity::High,
                    description: format!(
                        "Credential not rotated in {} days (max: {})",
                        days_since_rotation,
                        self.rotation_interval_days
                    ),
                    remediation: "Enable automatic rotation or rotate manually".to_string(),
                });
                non_compliant_count += 1;
            } else {
                compliant_count += 1;
            }

            // Check if rotation is paused
            if schedule.paused {
                findings.push(ComplianceFinding {
                    credential_id: schedule.credential_id.clone(),
                    requirement: "8.6.3".to_string(),
                    severity: Severity::Medium,
                    description: "Rotation is paused".to_string(),
                    remediation: "Resume rotation schedule".to_string(),
                });
            }
        }

        PCIDSSComplianceReport {
            timestamp: Utc::now(),
            compliant_count,
            non_compliant_count,
            findings,
            overall_status: if non_compliant_count == 0 {
                ComplianceStatus::Compliant
            } else {
                ComplianceStatus::NonCompliant
            },
        }
    }

    fn is_cardholder_data_provider(&self, credential_id: &str) -> bool {
        self.cardholder_data_providers
            .iter()
            .any(|p| credential_id.to_lowercase().contains(p))
    }
}

#[derive(Debug, Serialize)]
pub struct PCIDSSComplianceReport {
    pub timestamp: DateTime<Utc>,
    pub compliant_count: u32,
    pub non_compliant_count: u32,
    pub findings: Vec<ComplianceFinding>,
    pub overall_status: ComplianceStatus,
}

#[derive(Debug, Serialize)]
pub struct ComplianceFinding {
    pub credential_id: String,
    pub requirement: String,
    pub severity: Severity,
    pub description: String,
    pub remediation: String,
}

#[derive(Debug, Clone, Copy, Serialize)]
pub enum Severity {
    Low,
    Medium,
    High,
    Critical,
}

#[derive(Debug, Clone, Copy, Serialize)]
pub enum ComplianceStatus {
    Compliant,
    NonCompliant,
    PartiallyCompliant,
}
```

---

## 6. Break-Glass Recovery

### 6.1 Recovery Module

```rust
// recovery/break_glass.rs

use crate::recovery::shards::ShamirSecretSharing;
use chrono::{DateTime, Utc};
use serde::{Deserialize, Serialize};

pub struct BreakGlassRecovery {
    /// Configuration
    config: BreakGlassConfig,

    /// Shamir secret sharing for multi-sig recovery
    shamir: ShamirSecretSharing,

    /// Audit chain for emergency actions
    audit_chain: AuditChain,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct BreakGlassConfig {
    /// M of N threshold
    pub threshold: u8,
    pub total_shards: u8,

    /// Recovery contacts
    pub contacts: Vec<RecoveryContact>,

    /// Hardware fallback info
    pub hardware_fallback: Option<HardwareFallback>,

    /// Audit endpoint
    pub audit_endpoint: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct RecoveryContact {
    pub name: String,
    pub role: String,  // "user", "legal_counsel", "family"
    pub contact_method: ContactMethod,
    pub public_key: Vec<u8>,
    pub shard_index: u8,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub enum ContactMethod {
    Email(String),
    Phone(String),
    Signal(String),
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct HardwareFallback {
    pub key_type: String,  // "yubikey"
    pub key_id: String,
    pub location_hint: String,  // "Physical safe, home office"
}

impl BreakGlassRecovery {
    pub fn new(config: BreakGlassConfig) -> Self {
        let shamir = ShamirSecretSharing::new(
            config.threshold,
            config.total_shards,
        );

        Self {
            config,
            shamir,
            audit_chain: AuditChain::new(),
        }
    }

    /// Initialize recovery shards from master key
    pub fn setup_recovery(
        &mut self,
        master_key: &[u8],
    ) -> Result<Vec<EncryptedShard>, RecoveryError> {
        let shards = self.shamir.split(master_key)?;

        // Encrypt each shard for its recipient
        let encrypted_shards: Vec<_> = shards
            .into_iter()
            .enumerate()
            .map(|(i, shard)| {
                let contact = &self.config.contacts[i];
                let encrypted = self.encrypt_for_recipient(&shard, &contact.public_key);
                EncryptedShard {
                    index: i as u8,
                    recipient: contact.name.clone(),
                    encrypted_data: encrypted,
                }
            })
            .collect();

        // Audit this action
        self.audit_chain.append(AuditEvent::RecoverySetup {
            timestamp: Utc::now(),
            threshold: self.config.threshold,
            total_shards: self.config.total_shards,
            recipients: self.config.contacts.iter().map(|c| c.name.clone()).collect(),
        });

        Ok(encrypted_shards)
    }

    /// Initiate break-glass recovery
    pub async fn initiate_recovery(
        &mut self,
        reason: &str,
    ) -> Result<RecoverySession, RecoveryError> {
        let session_id = uuid::Uuid::new_v4().to_string();

        // Log initiation
        self.audit_chain.append(AuditEvent::RecoveryInitiated {
            timestamp: Utc::now(),
            session_id: session_id.clone(),
            reason: reason.to_string(),
        });

        // Check hardware fallback first
        if let Some(ref hw) = self.config.hardware_fallback {
            println!("Hardware fallback available: {}", hw.location_hint);
            println!("Insert hardware key and press Enter to continue...");
            // In real implementation, would check for hardware key
        }

        // Notify recovery contacts
        for contact in &self.config.contacts {
            self.notify_contact(contact, &session_id).await?;
        }

        Ok(RecoverySession {
            id: session_id,
            initiated_at: Utc::now(),
            shards_collected: Vec::new(),
            status: RecoveryStatus::WaitingForShards,
        })
    }

    /// Submit a recovery shard
    pub fn submit_shard(
        &mut self,
        session: &mut RecoverySession,
        shard_index: u8,
        decrypted_shard: Vec<u8>,
        authorizer: &str,
    ) -> Result<Option<Vec<u8>>, RecoveryError> {
        session.shards_collected.push((shard_index, decrypted_shard));

        // Log submission
        self.audit_chain.append(AuditEvent::ShardSubmitted {
            timestamp: Utc::now(),
            session_id: session.id.clone(),
            shard_index,
            authorizer: authorizer.to_string(),
        });

        // Check if we have enough shards
        if session.shards_collected.len() >= self.config.threshold as usize {
            let shards: Vec<_> = session.shards_collected
                .iter()
                .map(|(idx, data)| (*idx, data.clone()))
                .collect();

            let master_key = self.shamir.combine(&shards)?;

            session.status = RecoveryStatus::Complete;

            // Log completion
            self.audit_chain.append(AuditEvent::RecoveryComplete {
                timestamp: Utc::now(),
                session_id: session.id.clone(),
                authorizers: session.shards_collected
                    .iter()
                    .map(|(idx, _)| self.config.contacts[*idx as usize].name.clone())
                    .collect(),
            });

            Ok(Some(master_key))
        } else {
            Ok(None)
        }
    }

    async fn notify_contact(
        &self,
        contact: &RecoveryContact,
        session_id: &str,
    ) -> Result<(), RecoveryError> {
        let message = format!(
            "URGENT: Break-glass recovery initiated.\n\
             Session ID: {}\n\
             Please provide your recovery shard.\n\
             Contact: {}",
            session_id,
            contact.name
        );

        match &contact.contact_method {
            ContactMethod::Email(addr) => {
                tracing::info!("Notifying {} via email: {}", contact.name, addr);
                // Would send actual email here
            }
            ContactMethod::Phone(number) => {
                tracing::info!("Notifying {} via phone: {}", contact.name, number);
                // Would send SMS here
            }
            ContactMethod::Signal(id) => {
                tracing::info!("Notifying {} via Signal: {}", contact.name, id);
                // Would send Signal message here
            }
        }

        Ok(())
    }

    fn encrypt_for_recipient(&self, shard: &[u8], public_key: &[u8]) -> Vec<u8> {
        // Use X25519 + ChaCha20-Poly1305 in real implementation
        // Placeholder for now
        shard.to_vec()
    }
}

#[derive(Debug)]
pub struct RecoverySession {
    pub id: String,
    pub initiated_at: DateTime<Utc>,
    pub shards_collected: Vec<(u8, Vec<u8>)>,
    pub status: RecoveryStatus,
}

#[derive(Debug, Clone, Copy)]
pub enum RecoveryStatus {
    WaitingForShards,
    Complete,
    Expired,
    Aborted,
}

#[derive(Debug, Serialize)]
pub struct EncryptedShard {
    pub index: u8,
    pub recipient: String,
    pub encrypted_data: Vec<u8>,
}

#[derive(Debug, thiserror::Error)]
pub enum RecoveryError {
    #[error("Not enough shards")]
    NotEnoughShards,

    #[error("Invalid shard")]
    InvalidShard,

    #[error("Notification failed: {0}")]
    NotificationFailed(String),

    #[error("Shamir error: {0}")]
    ShamirError(String),
}

// Audit chain for immutable logging
pub struct AuditChain {
    events: Vec<AuditEntry>,
}

impl AuditChain {
    pub fn new() -> Self {
        Self { events: Vec::new() }
    }

    pub fn append(&mut self, event: AuditEvent) {
        let previous_hash = self.events.last()
            .map(|e| e.hash.clone())
            .unwrap_or_else(|| "genesis".to_string());

        let entry = AuditEntry {
            event,
            previous_hash,
            hash: "computed_hash".to_string(),  // Would compute actual hash
        };

        self.events.push(entry);
    }
}

#[derive(Debug)]
struct AuditEntry {
    event: AuditEvent,
    previous_hash: String,
    hash: String,
}

#[derive(Debug, Serialize)]
enum AuditEvent {
    RecoverySetup {
        timestamp: DateTime<Utc>,
        threshold: u8,
        total_shards: u8,
        recipients: Vec<String>,
    },
    RecoveryInitiated {
        timestamp: DateTime<Utc>,
        session_id: String,
        reason: String,
    },
    ShardSubmitted {
        timestamp: DateTime<Utc>,
        session_id: String,
        shard_index: u8,
        authorizer: String,
    },
    RecoveryComplete {
        timestamp: DateTime<Utc>,
        session_id: String,
        authorizers: Vec<String>,
    },
}
```

---

## 7. Database Schema Extensions

```sql
-- Add to existing Locksmith schema

-- Rotation schedules
CREATE TABLE rotation_schedules (
    id TEXT PRIMARY KEY,
    credential_id TEXT NOT NULL,
    policy_id TEXT NOT NULL,
    next_rotation_at INTEGER NOT NULL,
    last_rotation_at INTEGER,
    last_rotation_result TEXT,  -- JSON: RotationResult
    consecutive_failures INTEGER DEFAULT 0,
    paused INTEGER DEFAULT 0,
    paused_reason TEXT,
    created_at INTEGER NOT NULL,
    updated_at INTEGER NOT NULL,
    FOREIGN KEY (credential_id) REFERENCES credentials(id),
    FOREIGN KEY (policy_id) REFERENCES rotation_policies(id)
);

-- Rotation policies
CREATE TABLE rotation_policies (
    id TEXT PRIMARY KEY,
    credential_id TEXT NOT NULL,
    provider TEXT NOT NULL,
    interval_days INTEGER NOT NULL,
    strategy TEXT NOT NULL,  -- JSON: RotationStrategy
    notification_days TEXT,  -- JSON array
    require_approval INTEGER DEFAULT 0,
    cron_expression TEXT,
    enabled INTEGER DEFAULT 1,
    created_at INTEGER NOT NULL,
    updated_at INTEGER NOT NULL,
    FOREIGN KEY (credential_id) REFERENCES credentials(id)
);

-- Rotation history
CREATE TABLE rotation_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    credential_id TEXT NOT NULL,
    policy_id TEXT NOT NULL,
    timestamp INTEGER NOT NULL,
    success INTEGER NOT NULL,
    old_key_fragment TEXT,
    new_key_fragment TEXT,
    duration_ms INTEGER,
    error TEXT,
    approved_by TEXT,
    FOREIGN KEY (credential_id) REFERENCES credentials(id)
);

-- Circuit breaker state
CREATE TABLE circuit_breaker_state (
    id TEXT PRIMARY KEY,
    provider TEXT NOT NULL UNIQUE,
    state TEXT NOT NULL,  -- 'closed', 'open', 'half_open'
    failure_count INTEGER DEFAULT 0,
    success_count INTEGER DEFAULT 0,
    last_failure_at INTEGER,
    state_changed_at INTEGER NOT NULL,
    total_trips INTEGER DEFAULT 0
);

-- Break-glass events (immutable audit chain)
CREATE TABLE break_glass_events (
    id TEXT PRIMARY KEY,
    sequence_number INTEGER NOT NULL,
    timestamp INTEGER NOT NULL,
    event_type TEXT NOT NULL,
    event_data TEXT NOT NULL,  -- JSON
    hash TEXT NOT NULL UNIQUE,
    previous_hash TEXT NOT NULL,
    UNIQUE(sequence_number)
);

-- Recovery shards
CREATE TABLE recovery_shards (
    id TEXT PRIMARY KEY,
    holder_name TEXT NOT NULL,
    holder_contact TEXT NOT NULL,  -- Encrypted
    holder_role TEXT NOT NULL,
    public_key BLOB NOT NULL,
    shard_index INTEGER NOT NULL,
    created_at INTEGER NOT NULL,
    revoked_at INTEGER,
    UNIQUE(shard_index)
);

-- Compliance reports
CREATE TABLE compliance_reports (
    id TEXT PRIMARY KEY,
    report_type TEXT NOT NULL,  -- 'pci_dss', 'gdpr', 'regulation_e'
    timestamp INTEGER NOT NULL,
    status TEXT NOT NULL,
    findings TEXT NOT NULL,  -- JSON
    generated_by TEXT
);

-- Indexes
CREATE INDEX idx_rotation_schedules_next ON rotation_schedules(next_rotation_at);
CREATE INDEX idx_rotation_schedules_cred ON rotation_schedules(credential_id);
CREATE INDEX idx_rotation_history_cred ON rotation_history(credential_id);
CREATE INDEX idx_rotation_history_time ON rotation_history(timestamp);
CREATE INDEX idx_circuit_breaker_provider ON circuit_breaker_state(provider);
CREATE INDEX idx_break_glass_seq ON break_glass_events(sequence_number);
CREATE INDEX idx_compliance_type_time ON compliance_reports(report_type, timestamp);
```

---

## 8. CLI Extensions

```rust
// cli/commands.rs - add to existing

/// Rotation subcommands
#[derive(Subcommand)]
pub enum RotationCommands {
    /// List rotation schedules
    List,

    /// Add rotation policy
    Add {
        #[arg(long)]
        credential: String,

        #[arg(long)]
        interval_days: u32,

        #[arg(long)]
        strategy: String,

        #[arg(long)]
        require_approval: bool,
    },

    /// Trigger immediate rotation
    Now {
        credential: String,
    },

    /// Pause rotation
    Pause {
        credential: String,

        #[arg(long)]
        reason: String,
    },

    /// Resume rotation
    Resume {
        credential: String,
    },

    /// Show rotation history
    History {
        #[arg(long)]
        credential: Option<String>,

        #[arg(long, default_value = "10")]
        limit: u32,
    },
}

/// Compliance subcommands
#[derive(Subcommand)]
pub enum ComplianceCommands {
    /// Show compliance status
    Status,

    /// Generate compliance report
    Report {
        #[arg(long)]
        format: Option<String>,  // json, pdf, html

        #[arg(long)]
        output: Option<PathBuf>,
    },

    /// PCI-DSS specific check
    PciDss,

    /// Audit log export
    Audit {
        #[arg(long, default_value = "90")]
        days: u32,
    },
}

/// Breach monitoring subcommands
#[derive(Subcommand)]
pub enum BreachCommands {
    /// Check all credentials for breaches
    Check,

    /// Subscribe email to breach alerts
    Subscribe {
        email: String,
    },

    /// Unsubscribe from alerts
    Unsubscribe {
        email: String,
    },
}

/// Emergency/recovery subcommands
#[derive(Subcommand)]
pub enum EmergencyCommands {
    /// Initiate break-glass recovery
    BreakGlass {
        #[arg(long)]
        reason: String,
    },

    /// Setup recovery shards
    SetupRecovery,

    /// Submit recovery shard
    SubmitShard {
        #[arg(long)]
        session_id: String,

        #[arg(long)]
        shard_file: PathBuf,
    },
}
```

---

## 9. Testing Strategy

### 9.1 Unit Tests

```rust
#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_circuit_breaker_opens_on_threshold() {
        let mut breaker = RotationCircuitBreaker::new("test", 3, 60);

        assert!(breaker.should_proceed());

        breaker.record_failure();
        breaker.record_failure();
        assert!(breaker.should_proceed());

        breaker.record_failure();
        assert!(!breaker.should_proceed());
        assert_eq!(breaker.state(), CircuitState::Open);
    }

    #[test]
    fn test_circuit_breaker_half_open_recovery() {
        let mut breaker = RotationCircuitBreaker::new("test", 2, 0);

        breaker.record_failure();
        breaker.record_failure();
        assert_eq!(breaker.state(), CircuitState::Open);

        // Simulate timeout elapsed
        breaker.state_changed_at = Utc::now() - chrono::Duration::seconds(1);
        assert!(breaker.should_proceed());
        assert_eq!(breaker.state(), CircuitState::HalfOpen);

        breaker.record_success();
        breaker.record_success();
        assert_eq!(breaker.state(), CircuitState::Closed);
    }

    #[test]
    fn test_pci_dss_compliance_check() {
        let checker = PCIDSSChecker::new();

        let schedules = vec![
            RotationSchedule {
                credential_id: "stripe-api".to_string(),
                last_rotation: Some(Utc::now() - chrono::Duration::days(45)),
                ..Default::default()
            },
        ];

        let report = checker.check_compliance(&schedules);
        assert_eq!(report.non_compliant_count, 1);
        assert!(report.findings.iter().any(|f| f.requirement == "8.6.3"));
    }
}
```

### 9.2 Integration Tests

```rust
#[tokio::test]
async fn test_stripe_rotation_flow() {
    // Use Stripe test mode
    let rotator = StripeRotator::new("sk_test_...");

    let key = rotator.create_restricted_key(
        "test-rotation-key",
        &[StripePermission {
            resource: "charges".to_string(),
            action: "read".to_string(),
        }],
    ).await.unwrap();

    assert!(key.secret.starts_with("rk_test_"));

    // Clean up
    rotator.revoke_key(&key.id).await.unwrap();
}
```

---

## 10. Deployment Checklist

- [ ] Rotation engine integrated with Locksmith core
- [ ] Circuit breakers configured per provider
- [ ] Jail egress policies updated for rotation endpoints
- [ ] Provider specs created (Stripe, Plaid)
- [ ] PCI-DSS compliance checker implemented
- [ ] Break-glass recovery tested with real contacts
- [ ] CLI commands documented
- [ ] Database migrations created
- [ ] Audit logging enabled
- [ ] Monitoring dashboards configured

---

*Spec Version: 1.0*
*Last Updated: 2026-02-03*
*Target Phase: Locksmith 2.5 (Autonomous Rotation)*
