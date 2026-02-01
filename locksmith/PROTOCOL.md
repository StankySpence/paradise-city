# Locksmith Protocol

**Building:** Locksmith
**Purpose:** Secure Credential Management
**Status:** Active (Phase 1)
**Last Updated:** 2026-01-23
**Completion:** Phase 1 complete; Phases 2-6 planned

---

## Mission

The Locksmith is the secure credential identity layer for Paradise City. The craftsman who forges, stores, and manages all keys for APIs, MCPs, and agent authentication.

---

## Core Capabilities

### Encrypted Vault
- SQLCipher-encrypted SQLite database
- Master key in macOS Keychain (Secure Enclave backed)
- AES-256-GCM encryption for all credentials
- Full audit trail of all access

### CLI Interface
```bash
ks init                      # Initialize vault
ks get <provider>            # Get credential
ks set <provider>            # Set credential
ks list                      # List providers
ks status                    # Vault status
ks health                    # Check credential health
```

### Claude Code Integration
```json
{
  "env": {
    "ANTHROPIC_API_KEY": {
      "apiKeyHelper": "ks get anthropic"
    }
  }
}
```

---

## Security Tiers (Phase 4)

| Tier | Auth Method | Operations |
|------|-------------|------------|
| Bronze | Password | View, list |
| Silver | Biometric | Read credentials |
| Gold | Biometric + 2FA | Deploy, push, send |
| Platinum | Hardware key | Rotate, delete, admin |

---

## Agent Integration

The Locksmith provides credentials to Paradise City agents:

| Agent | Access Level | Scopes |
|-------|--------------|--------|
| Factory | Silver | read:all |
| Test Track | Bronze | read:test_* |
| Port | Silver | read:external |
| City Hall | Gold | read:all, rotate |

---

## Roadmap

See [MASTER_PLAN.md](MASTER_PLAN.md) for full 6-phase implementation plan.

| Phase | Name | Status |
|-------|------|--------|
| 1 | Core Vault | In Progress |
| 2 | Intelligence | Planned |
| 3 | HUD | Planned |
| 4 | Approval Flows | Planned |
| 5 | Multi-Device | Planned |
| 6 | Ecosystem | Planned |

---

## Postal Routes

```json
{
  "from": "locksmith",
  "to": "*",
  "type": "credential_request",
  "description": "Any building can request credentials"
}
```

---

## Files

```
locksmith/
├── PROTOCOL.md          # This file
├── MASTER_PLAN.md       # Full implementation plan
├── Cargo.toml           # Rust dependencies
└── src/
    ├── main.rs          # CLI entry
    ├── lib.rs           # Library exports
    ├── vault/           # Encryption, keychain, storage
    ├── cli/             # Command implementations
    ├── audit/           # Audit logging
    ├── providers/       # Provider specs
    └── health/          # Health checks
```

---

**Status:** Phase 1 MVP in development
