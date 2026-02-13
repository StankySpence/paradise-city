# Keysmith Master Implementation Plan

**Version**: 1.0
**Created**: 2026-01-10
**Author**: Dru Garman
**Status**: Planning

---

## Vision Statement

Keysmith is the secure credential identity layer for the agentic future. "Sign in with Keysmith" for APIs, MCPs, and developer services.

---

## Phase Overview

| Phase | Name | Duration | Deliverable |
|-------|------|----------|-------------|
| **1** | Core Vault | 2-3 weeks | Encrypted vault + CLI + Claude Code integration |
| **2** | Intelligence | 3-4 weeks | Provider knowledge + health checks + alerts |
| **3** | HUD | 2-3 weeks | Menu bar app + goal-oriented interface |
| **4** | Approval Flows | 3-4 weeks | Security tiers + agent approval system |
| **5** | Multi-Device | 6-8 weeks | Watchtower architecture + mobile app |
| **6** | Ecosystem | Ongoing | Browser extension + SDK + marketplace |

**Total to Full Vision**: ~6 months solo, 3 months with help

---

## Phase 1: Core Vault (MVP)

### Goal
Encrypted credential storage with CLI access and Claude Code integration.

### Deliverables

#### 1.1 Encrypted Vault
- [ ] SQLCipher-encrypted SQLite database
- [ ] Master key stored in macOS Keychain (Secure Enclave backed)
- [ ] Vault location: `~/.keysmith/vault.db`
- [ ] Config location: `~/.keysmith/config.toml`

#### 1.2 Data Schema (MVP Subset)
```sql
-- Core tables only for Phase 1
CREATE TABLE credentials (
    id TEXT PRIMARY KEY,
    provider TEXT NOT NULL,
    credential_type TEXT NOT NULL,  -- api_key, oauth_token, password
    encrypted_value BLOB NOT NULL,
    label TEXT,
    created_at INTEGER NOT NULL,
    updated_at INTEGER NOT NULL,
    last_used_at INTEGER,
    expires_at INTEGER,
    metadata TEXT  -- JSON for provider-specific data
);

CREATE TABLE audit_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp INTEGER NOT NULL,
    action TEXT NOT NULL,  -- get, set, delete, list
    credential_id TEXT,
    agent TEXT,  -- which tool requested it
    result TEXT NOT NULL,  -- success, denied, error
    context TEXT  -- JSON for additional info
);

CREATE INDEX idx_credentials_provider ON credentials(provider);
CREATE INDEX idx_audit_timestamp ON audit_log(timestamp);
```

#### 1.3 CLI Interface
```bash
# Core commands
ks init                      # Initialize vault with master key
ks lock                      # Lock vault (clear memory)
ks unlock                    # Unlock vault (biometric prompt)
ks status                    # Show vault status

# Credential operations
ks get <provider>            # Get credential (outputs to stdout)
ks set <provider>            # Set credential (reads from stdin or prompts)
ks list                      # List all providers
ks delete <provider>         # Delete credential
ks rotate <provider>         # Mark for rotation (Phase 2 implements actual rotation)

# Import/Export
ks import <file>             # Import from JSON/1Password export
ks export                    # Export to encrypted JSON
```

#### 1.4 Claude Code Integration
```json
// ~/.claude/settings.json
{
  "env": {
    "ANTHROPIC_API_KEY": {
      "apiKeyHelper": "ks get anthropic"
    },
    "OPENAI_API_KEY": {
      "apiKeyHelper": "ks get openai"
    }
  }
}
```

#### 1.5 Security Implementation
- AES-256-GCM for credential encryption
- Argon2id for key derivation (if password fallback needed)
- Memory wiping after credential use (best effort via `secureZeroMemory`)
- No credential ever written to disk unencrypted
- Audit log for all access

### Technical Decisions

| Decision | Choice | Rationale |
|----------|--------|-----------|
| Language | Rust | Memory safety, no runtime, fast startup |
| Database | SQLite + SQLCipher | Mature, single-file, encrypted at rest |
| Key Storage | macOS Keychain | Secure Enclave backed, biometric support |
| Config Format | TOML | Human-readable, Rust ecosystem standard |

### Success Criteria
- [ ] `ks get anthropic` returns API key in <100ms
- [ ] Vault survives machine restart
- [ ] Biometric unlock works
- [ ] Claude Code successfully uses credentials via apiKeyHelper
- [ ] Audit log captures all access

### Files to Create
```
keysmith/
├── Cargo.toml
├── src/
│   ├── main.rs              # CLI entry point
│   ├── lib.rs               # Library exports
│   ├── vault/
│   │   ├── mod.rs
│   │   ├── crypto.rs        # Encryption/decryption
│   │   ├── keychain.rs      # macOS Keychain integration
│   │   └── storage.rs       # SQLite operations
│   ├── cli/
│   │   ├── mod.rs
│   │   ├── commands.rs      # Command implementations
│   │   └── output.rs        # Formatting
│   └── audit/
│       └── mod.rs           # Audit logging
├── tests/
│   ├── vault_tests.rs
│   └── cli_tests.rs
└── README.md
```

---

## Phase 2: Intelligence

### Goal
Make Keysmith aware of credential health, expiration, and provider-specific behavior.

### Deliverables

#### 2.1 Provider Knowledge Base
```toml
# ~/.keysmith/providers/anthropic.toml
[provider]
name = "Anthropic"
type = "api_key"
key_format = "sk-ant-api03-*"
docs_url = "https://console.anthropic.com/settings/keys"

[health_check]
method = "api_call"
endpoint = "https://api.anthropic.com/v1/messages"
test_payload = '{"model":"claude-haiku-4-5-20251001","max_tokens":1,"messages":[{"role":"user","content":"hi"}]}'
success_codes = [200]
auth_header = "x-api-key"

[expiration]
type = "none"  # API keys don't expire unless revoked

[rotation]
supported = false
manual_url = "https://console.anthropic.com/settings/keys"
```

#### 2.2 Health Check System
- [ ] Background health checks (configurable interval, default 1hr)
- [ ] Credential status: `healthy`, `expiring`, `expired`, `revoked`, `unknown`
- [ ] Notification on status change
- [ ] `ks health` command for manual check

#### 2.3 Expiration Tracking
- [ ] Parse OAuth token expiry from JWT
- [ ] Track API key creation dates
- [ ] Alert X days before expiration (configurable)
- [ ] `ks expiring` shows credentials needing attention

#### 2.4 Extended Schema
```sql
-- Add to Phase 1 schema
ALTER TABLE credentials ADD COLUMN health_status TEXT DEFAULT 'unknown';
ALTER TABLE credentials ADD COLUMN last_health_check INTEGER;
ALTER TABLE credentials ADD COLUMN health_error TEXT;

CREATE TABLE providers (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    spec TEXT NOT NULL,  -- TOML spec as text
    updated_at INTEGER NOT NULL
);

CREATE TABLE health_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    credential_id TEXT NOT NULL,
    timestamp INTEGER NOT NULL,
    status TEXT NOT NULL,
    latency_ms INTEGER,
    error TEXT,
    FOREIGN KEY (credential_id) REFERENCES credentials(id)
);
```

#### 2.5 CLI Extensions
```bash
ks health                    # Check all credentials
ks health <provider>         # Check specific credential
ks expiring                  # List expiring credentials
ks providers                 # List known providers
ks providers add <file>      # Add custom provider spec
```

### Provider Specs to Create (Initial Set)
- [ ] Anthropic
- [ ] OpenAI
- [ ] GitHub (PAT + OAuth)
- [ ] Vercel
- [ ] Railway
- [ ] Stripe
- [ ] AWS (access key)
- [ ] Supabase
- [ ] Cloudflare
- [ ] Netlify

### Success Criteria
- [ ] Health checks run in background without blocking CLI
- [ ] `ks health` completes in <5s for 10 credentials
- [ ] Expiration alerts fire correctly
- [ ] Provider specs are user-extensible

---

## Phase 3: HUD (Heads-Up Display)

### Goal
Visual interface showing goal-oriented view of credentials and system status.

### Deliverables

#### 3.1 Menu Bar App (macOS)
- [ ] System tray icon with status indicator
- [ ] Quick access to common operations
- [ ] Credential health dashboard
- [ ] Approval request notifications (prep for Phase 4)

#### 3.2 Goal-Oriented Interface
```
┌─────────────────────────────────────────┐
│  Keysmith                    🟢 Healthy │
├─────────────────────────────────────────┤
│                                         │
│  GOALS                                  │
│  ├─ Ship SaaS                          │
│  │   ✓ GitHub   ✓ Vercel   ✗ Stripe   │
│  │   [Add Stripe →]                    │
│  │                                      │
│  ├─ AI Development                     │
│  │   ✓ Anthropic   ✓ OpenAI           │
│  │   ⚠ OpenAI expires in 5 days       │
│  │                                      │
│  └─ [+ Add Goal]                       │
│                                         │
├─────────────────────────────────────────┤
│  ALERTS                                 │
│  ⚠ 1 credential expiring               │
│  ℹ 2 health checks pending             │
│                                         │
├─────────────────────────────────────────┤
│  [🔒 Lock]  [⚙ Settings]  [📊 Full UI] │
└─────────────────────────────────────────┘
```

#### 3.3 Extended Schema
```sql
CREATE TABLE goals (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    description TEXT,
    created_at INTEGER NOT NULL,
    archived INTEGER DEFAULT 0
);

CREATE TABLE goal_credentials (
    goal_id TEXT NOT NULL,
    credential_id TEXT NOT NULL,
    required INTEGER DEFAULT 1,  -- 1 = required, 0 = optional
    PRIMARY KEY (goal_id, credential_id),
    FOREIGN KEY (goal_id) REFERENCES goals(id),
    FOREIGN KEY (credential_id) REFERENCES credentials(id)
);

CREATE TABLE goal_templates (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    description TEXT,
    required_providers TEXT NOT NULL,  -- JSON array
    optional_providers TEXT  -- JSON array
);
```

#### 3.4 Goal Templates (Built-in)
- [ ] "Ship SaaS" → GitHub, hosting (Vercel/Railway/Netlify), database, payments
- [ ] "AI Development" → Anthropic, OpenAI, local models
- [ ] "Content Creation" → Social media, scheduling, analytics
- [ ] "Freelance Client" → Isolated workspace template

### Technical Decisions

| Decision | Choice | Rationale |
|----------|--------|-----------|
| Framework | Tauri | Rust backend reuse, small binary, native feel |
| UI | SvelteKit | Fast, small bundle, good DX |
| IPC | Tauri commands | Direct Rust function calls |

### Success Criteria
- [ ] Menu bar app launches in <500ms
- [ ] Hot reload on credential changes
- [ ] Goals correctly track credential completion
- [ ] Native notifications work

---

## Phase 4: Approval Flows

### Goal
Implement security tiers and agent approval system for sensitive operations.

### Deliverables

#### 4.1 Security Tiers
| Tier | Auth Method | Operations |
|------|-------------|------------|
| Bronze | Password only | View dashboard, list credentials |
| Silver | Biometric | Read credentials, standard API access |
| Gold | Biometric + 2FA/Phone | Push to git, deploy, send messages |
| Platinum | Hardware key | Rotate, delete, admin operations |

#### 4.2 Agent Registration
```bash
ks agent register "Claude Code" --trust-level silver
ks agent register "CI Pipeline" --trust-level bronze --scope "read:anthropic,read:openai"
ks agent list
ks agent revoke <agent-id>
```

#### 4.3 Approval Request System
```
┌─────────────────────────────────────┐
│  APPROVAL REQUESTED                 │
├─────────────────────────────────────┤
│                                     │
│  Agent: Claude Code                 │
│  Action: git push to main           │
│  Repository: keysmith               │
│  Files: 3 changed                   │
│                                     │
│  Required: Gold tier                │
│  Your level: Silver (biometric)     │
│                                     │
│  [Approve with Touch ID]  [Deny]    │
│                                     │
└─────────────────────────────────────┘
```

#### 4.4 Extended Schema
```sql
CREATE TABLE agents (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    trust_level TEXT NOT NULL,  -- bronze, silver, gold, platinum
    scopes TEXT,  -- JSON array of allowed operations
    created_at INTEGER NOT NULL,
    last_used_at INTEGER,
    revoked INTEGER DEFAULT 0
);

CREATE TABLE approval_rules (
    id TEXT PRIMARY KEY,
    action_pattern TEXT NOT NULL,  -- regex for action matching
    required_tier TEXT NOT NULL,
    conditions TEXT,  -- JSON for additional conditions
    enabled INTEGER DEFAULT 1
);

CREATE TABLE approval_requests (
    id TEXT PRIMARY KEY,
    agent_id TEXT NOT NULL,
    action TEXT NOT NULL,
    context TEXT,  -- JSON
    required_tier TEXT NOT NULL,
    status TEXT NOT NULL,  -- pending, approved, denied, expired
    created_at INTEGER NOT NULL,
    responded_at INTEGER,
    response_device TEXT,
    FOREIGN KEY (agent_id) REFERENCES agents(id)
);
```

#### 4.5 Default Approval Rules
```toml
# Built-in rules
[[rules]]
action = "git:push:*"
tier = "gold"
description = "Push to any git repository"

[[rules]]
action = "git:push:main"
tier = "gold"
description = "Push to main branch"

[[rules]]
action = "deploy:production"
tier = "gold"
description = "Deploy to production"

[[rules]]
action = "credential:rotate"
tier = "platinum"
description = "Rotate any credential"

[[rules]]
action = "credential:delete"
tier = "platinum"
description = "Delete any credential"

[[rules]]
action = "send:email"
tier = "gold"
description = "Send email"

[[rules]]
action = "purchase:*"
tier = "platinum"
description = "Make any purchase"
```

#### 4.6 MCP Server Implementation
```rust
// MCP tool definitions
#[derive(Serialize)]
struct KeysmithTools {
    tools: Vec<Tool>,
}

// Tools exposed via MCP
// - keysmith_get_credential
// - keysmith_request_approval
// - keysmith_check_approval_status
// - keysmith_list_available_credentials
```

### Success Criteria
- [ ] Agents can request credentials with appropriate tier
- [ ] Approval prompts appear in HUD
- [ ] Denied requests are logged
- [ ] Timeout on pending approvals (configurable, default 5min)

---

## Phase 5: Multi-Device (Watchtower)

### Goal
Secondary devices that receive approval requests and status updates without storing credentials.

### Deliverables

#### 5.1 Watchtower Architecture
```
┌─────────────────┐         ┌─────────────────┐
│ Primary (Mac)   │         │ Watchtower      │
│                 │         │ (Phone/Tablet)  │
│ Has vault       │◄───────►│ NO vault        │
│ Does work       │  E2E    │ Approves only   │
│ Encrypts all    │ Encrypted│ Views status   │
└─────────────────┘         └─────────────────┘
```

#### 5.2 Pairing Flow
1. Primary generates pairing QR code (contains ephemeral key)
2. Watchtower scans, sends back its public key
3. Both derive shared secret (X25519 + HKDF)
4. All future communication encrypted with shared secret

#### 5.3 Sync Protocol
```protobuf
// Messages between primary and watchtower
message ApprovalRequest {
    string request_id = 1;
    string agent_name = 2;
    string action = 3;
    string context = 4;
    string required_tier = 5;
    int64 expires_at = 6;
}

message ApprovalResponse {
    string request_id = 1;
    bool approved = 2;
    string auth_proof = 3;  // Signed by watchtower
}

message StatusUpdate {
    int32 healthy_count = 1;
    int32 warning_count = 2;
    int32 error_count = 3;
    repeated Alert alerts = 4;
}
```

#### 5.4 Sync Methods
| Method | Implementation | Trade-offs |
|--------|---------------|------------|
| P2P Local | mDNS discovery + direct TCP | Most secure, same network only |
| E2E Relay | WebSocket to relay server | Works anywhere, relay sees metadata |
| Self-hosted | Your own relay server | Full control, more setup |

#### 5.5 Mobile App (iOS/Android)
- [ ] Receive approval requests via push notification
- [ ] Biometric auth to approve
- [ ] View credential health dashboard
- [ ] Pair/unpair devices

#### 5.6 Extended Schema (Primary)
```sql
CREATE TABLE devices (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    device_type TEXT NOT NULL,  -- mac, iphone, android, web
    public_key BLOB NOT NULL,
    shared_secret BLOB NOT NULL,  -- Encrypted with master key
    last_seen INTEGER,
    status TEXT DEFAULT 'active',
    permissions TEXT,  -- JSON array
    created_at INTEGER NOT NULL
);

CREATE TABLE sync_queue (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    device_id TEXT NOT NULL,
    message_type TEXT NOT NULL,
    payload BLOB NOT NULL,  -- Encrypted
    created_at INTEGER NOT NULL,
    sent_at INTEGER,
    acked_at INTEGER,
    FOREIGN KEY (device_id) REFERENCES devices(id)
);
```

### Technical Decisions

| Decision | Choice | Rationale |
|----------|--------|-----------|
| Mobile Framework | React Native | Cross-platform, good ecosystem |
| Crypto | libsodium | Audited, battle-tested |
| Push | Firebase (Android) + APNs (iOS) | Standard, reliable |
| Relay Protocol | WebSocket + Noise protocol | Encrypted tunnel, low latency |

### Success Criteria
- [ ] Pairing completes in <30 seconds
- [ ] Approval notification arrives in <3 seconds
- [ ] Watchtower never receives actual credentials
- [ ] Works across networks (not just local)

---

## Phase 6: Ecosystem

### Goal
Browser extension, SDK for third parties, and connection marketplace.

### Deliverables

#### 6.1 Browser Extension
- [ ] Detect login forms, offer to save to Keysmith
- [ ] Autofill from vault (biometric required)
- [ ] OAuth flow interception → store tokens
- [ ] "Sign in with Keysmith" button injection

#### 6.2 "Sign in with Keysmith" SDK
```typescript
// For service providers to integrate
import { KeysmithAuth } from '@keysmith/sdk';

const auth = new KeysmithAuth({
  clientId: 'your-client-id',
  scopes: ['read:credentials', 'write:credentials'],
});

// Redirect to Keysmith for auth
auth.login();

// Handle callback
const { accessToken, user } = await auth.handleCallback();
```

#### 6.3 Connection Templates Marketplace
- [ ] Community-contributed connection templates
- [ ] "GitHub + Vercel auto-deploy" template
- [ ] "Stripe + Discord webhook" template
- [ ] Rating and review system
- [ ] One-click setup

#### 6.4 Team/Sharing Features
- [ ] Workspaces for credential isolation
- [ ] Share credentials with team members
- [ ] Role-based access control
- [ ] Audit log for shared credentials

#### 6.5 Extended Schema
```sql
CREATE TABLE workspaces (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    owner_id TEXT NOT NULL,
    created_at INTEGER NOT NULL
);

CREATE TABLE workspace_members (
    workspace_id TEXT NOT NULL,
    user_id TEXT NOT NULL,
    role TEXT NOT NULL,  -- owner, admin, member, readonly
    invited_at INTEGER NOT NULL,
    accepted_at INTEGER,
    PRIMARY KEY (workspace_id, user_id)
);

CREATE TABLE shared_credentials (
    id TEXT PRIMARY KEY,
    credential_id TEXT NOT NULL,
    workspace_id TEXT NOT NULL,
    shared_by TEXT NOT NULL,
    permissions TEXT NOT NULL,  -- JSON: read, use, rotate
    created_at INTEGER NOT NULL,
    expires_at INTEGER
);

CREATE TABLE connection_templates (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    description TEXT,
    author TEXT,
    requires TEXT NOT NULL,  -- JSON array of provider IDs
    setup_steps TEXT NOT NULL,  -- JSON array
    downloads INTEGER DEFAULT 0,
    rating REAL DEFAULT 0,
    created_at INTEGER NOT NULL
);
```

### Success Criteria
- [ ] Browser extension installs from Chrome/Firefox stores
- [ ] SDK allows third-party integration
- [ ] At least 10 connection templates available
- [ ] Team sharing works with proper access control

---

## Full Schema Reference

### Complete ERD

```
┌─────────────────────────────────────────────────────────────────────┐
│                        KEYSMITH SCHEMA                               │
├─────────────────────────────────────────────────────────────────────┤
│                                                                     │
│  PHASE 1: Core                                                      │
│  ┌─────────────┐     ┌─────────────┐                               │
│  │ credentials │     │ audit_log   │                               │
│  ├─────────────┤     ├─────────────┤                               │
│  │ id (PK)     │     │ id (PK)     │                               │
│  │ provider    │     │ timestamp   │                               │
│  │ type        │     │ action      │                               │
│  │ enc_value   │     │ cred_id(FK) │────────────────────┐          │
│  │ label       │     │ agent       │                    │          │
│  │ created_at  │     │ result      │                    │          │
│  │ updated_at  │     │ context     │                    │          │
│  │ last_used   │     └─────────────┘                    │          │
│  │ expires_at  │                                        │          │
│  │ metadata    │◄───────────────────────────────────────┘          │
│  └─────────────┘                                                   │
│        │                                                            │
│  PHASE 2: Intelligence                                              │
│  ┌─────────────┐     ┌─────────────────┐                           │
│  │ providers   │     │ health_history  │                           │
│  ├─────────────┤     ├─────────────────┤                           │
│  │ id (PK)     │     │ id (PK)         │                           │
│  │ name        │     │ cred_id (FK)    │───┐                       │
│  │ spec (TOML) │     │ timestamp       │   │                       │
│  │ updated_at  │     │ status          │   │                       │
│  └─────────────┘     │ latency_ms      │   │                       │
│                      │ error           │   │                       │
│                      └─────────────────┘   │                       │
│                                            │                       │
│  PHASE 3: HUD                              │                       │
│  ┌─────────────┐     ┌───────────────────┐ │                       │
│  │ goals       │     │ goal_credentials  │ │                       │
│  ├─────────────┤     ├───────────────────┤ │                       │
│  │ id (PK)     │◄────│ goal_id (FK)      │ │                       │
│  │ name        │     │ cred_id (FK)      │─┴─► credentials         │
│  │ description │     │ required          │                         │
│  │ created_at  │     └───────────────────┘                         │
│  │ archived    │                                                   │
│  └─────────────┘     ┌───────────────────┐                         │
│                      │ goal_templates    │                         │
│                      ├───────────────────┤                         │
│                      │ id (PK)           │                         │
│                      │ name              │                         │
│                      │ required_provs    │                         │
│                      │ optional_provs    │                         │
│                      └───────────────────┘                         │
│                                                                     │
│  PHASE 4: Approval Flows                                           │
│  ┌─────────────┐     ┌───────────────────┐                         │
│  │ agents      │     │ approval_rules    │                         │
│  ├─────────────┤     ├───────────────────┤                         │
│  │ id (PK)     │     │ id (PK)           │                         │
│  │ name        │     │ action_pattern    │                         │
│  │ trust_level │     │ required_tier     │                         │
│  │ scopes      │     │ conditions        │                         │
│  │ created_at  │     │ enabled           │                         │
│  │ last_used   │     └───────────────────┘                         │
│  │ revoked     │                                                   │
│  └─────────────┘     ┌───────────────────┐                         │
│        │             │ approval_requests │                         │
│        │             ├───────────────────┤                         │
│        └────────────►│ id (PK)           │                         │
│                      │ agent_id (FK)     │                         │
│                      │ action            │                         │
│                      │ context           │                         │
│                      │ required_tier     │                         │
│                      │ status            │                         │
│                      │ created_at        │                         │
│                      │ responded_at      │                         │
│                      └───────────────────┘                         │
│                                                                     │
│  PHASE 5: Multi-Device                                             │
│  ┌─────────────┐     ┌───────────────────┐                         │
│  │ devices     │     │ sync_queue        │                         │
│  ├─────────────┤     ├───────────────────┤                         │
│  │ id (PK)     │◄────│ device_id (FK)    │                         │
│  │ name        │     │ message_type      │                         │
│  │ device_type │     │ payload (enc)     │                         │
│  │ public_key  │     │ created_at        │                         │
│  │ shared_sec  │     │ sent_at           │                         │
│  │ last_seen   │     │ acked_at          │                         │
│  │ status      │     └───────────────────┘                         │
│  │ permissions │                                                   │
│  └─────────────┘                                                   │
│                                                                     │
│  PHASE 6: Ecosystem                                                │
│  ┌─────────────┐     ┌───────────────────┐                         │
│  │ workspaces  │     │ workspace_members │                         │
│  ├─────────────┤     ├───────────────────┤                         │
│  │ id (PK)     │◄────│ workspace_id (FK) │                         │
│  │ name        │     │ user_id           │                         │
│  │ owner_id    │     │ role              │                         │
│  │ created_at  │     │ invited_at        │                         │
│  └─────────────┘     │ accepted_at       │                         │
│                      └───────────────────┘                         │
│  ┌───────────────────┐   ┌───────────────────────┐                 │
│  │ shared_credentials│   │ connection_templates  │                 │
│  ├───────────────────┤   ├───────────────────────┤                 │
│  │ id (PK)           │   │ id (PK)               │                 │
│  │ cred_id (FK)      │   │ name                  │                 │
│  │ workspace_id (FK) │   │ description           │                 │
│  │ shared_by         │   │ author                │                 │
│  │ permissions       │   │ requires              │                 │
│  │ created_at        │   │ setup_steps           │                 │
│  │ expires_at        │   │ downloads             │                 │
│  └───────────────────┘   │ rating                │                 │
│                          └───────────────────────┘                 │
│                                                                     │
└─────────────────────────────────────────────────────────────────────┘
```

---

## Risk Register

| Risk | Likelihood | Impact | Mitigation |
|------|------------|--------|------------|
| Keychain API changes | Low | High | Abstract behind interface, test on beta macOS |
| SQLCipher vulnerabilities | Low | Critical | Pin version, monitor CVEs, have migration path |
| User loses master key | Medium | Critical | Recovery codes, trusted contacts, hardware key backup |
| MCP protocol changes | Medium | Medium | Version negotiation, maintain backwards compat |
| Provider APIs break | High | Medium | Graceful degradation, manual fallback paths |
| Scope creep | High | High | Strict phase gates, MVP-first mentality |

---

## Success Metrics

### Phase 1 (MVP)
- [ ] CLI commands complete in <100ms
- [ ] Zero plaintext secrets on disk
- [ ] Claude Code integration working
- [ ] Personal daily use for 2 weeks

### Phase 2 (Intelligence)
- [ ] 10+ provider specs implemented
- [ ] Health checks <5s for 10 credentials
- [ ] Expiration alerts fire correctly

### Phase 3 (HUD)
- [ ] App launch <500ms
- [ ] Goals correctly track completion
- [ ] Native notifications working

### Phase 4 (Approval Flows)
- [ ] Approval prompt appears in <1s
- [ ] Agents can't bypass tier requirements
- [ ] Audit log captures all decisions

### Phase 5 (Multi-Device)
- [ ] Pairing <30 seconds
- [ ] Notification delivery <3 seconds
- [ ] Zero credentials on watchtower

### Phase 6 (Ecosystem)
- [ ] Browser extension in stores
- [ ] 10+ connection templates
- [ ] At least 1 third-party SDK integration

---

## Open Questions

### Technical
1. **Cross-platform**: Linux/Windows support timeline?
2. **Credential type abstraction**: How unified can OAuth vs API key vs password handling be?
3. **Rotation automation**: Which providers support programmatic rotation?
4. **Memory protection**: What's actually achievable for memory clearing in Rust?

### Product
5. **Pricing**: What's free vs paid?
6. **Open source boundary**: Core open, cloud features paid?
7. **Team features**: When do multi-user features matter?
8. **Compliance**: SOC2, audit logs—priority level?

### Business
9. **Competition response**: If 1Password ships MCP support, what's the moat?
10. **Network effects**: How to bootstrap "Sign in with Keysmith" adoption?

---

## Next Actions

### Immediate (This Week)
- [ ] Initialize Rust project with Cargo
- [ ] Implement SQLCipher vault wrapper
- [ ] Implement macOS Keychain integration
- [ ] Create `ks init` and `ks set/get` commands
- [ ] Test with Claude Code apiKeyHelper

### This Month
- [ ] Complete Phase 1 MVP
- [ ] Personal daily use begins
- [ ] Start Phase 2 provider specs

---

*Last Updated: 2026-01-10*
*Next Review: After Phase 1 completion*
