# ADR 004: Feature Branch Workflow

**Status:** Accepted  
**Date:** 2026-02-16  
**Deciders:** Architecture Team  

---

## Context

Paradise City requires a Git workflow that:
1. Protects the main branch from breaking changes
2. Enables code review
3. Supports automated testing
4. Allows parallel development
5. Integrates with the agent system (Factory, Control Tower)

We evaluated three Git workflows:

### Option A: Trunk-Based Development

All commits go directly to main; feature flags control visibility.

```
main: A ──► B ──► C ──► D
            ↑     ↑
           [flag] [flag]
```

**Pros:**
- Simple branching model
- Fast integration
- No merge conflicts
- Easy continuous deployment

**Cons:**
- Risk of breaking main
- Requires comprehensive testing
- Harder to review large changes
- Feature flags add complexity
- Agents could commit broken code

### Option B: GitFlow

Strict branching: main, develop, feature, release, hotfix.

```
main:    A ─────────────────────► G (release)
            ↘                 ↗
develop:     B ──► C ──► D ──► F
                  ↑         ↑
feature/x:        D1 ──► D2   E1 ──► E2
```

**Pros:**
- Clear separation of concerns
- Supports multiple releases
- Hotfix capability

**Cons:**
- Overly complex for single-maintainer
- Merge-heavy
- Confusing for agents
- Slow integration

### Option C: Feature Branch Workflow (Selected)

Simple: main is protected; all work on feature branches; PR to merge.

```
main:       A ─────────────────────► F
               ↘         ↗     ↗
feature-1:     B ──► C ──┘     │
feature-2:                    D ──► E
```

**Pros:**
- Simple and clear
- Main always stable
- Easy code review
- Parallel development
- Agent-friendly

**Cons:**
- Requires discipline to delete branches
- Merge conflicts still possible

---

## Decision

We chose **Option C: Feature Branch Workflow** with the following conventions:

### Branch Protection

```
main/master:
├── Require PR reviews: 1 (human)
├── Require status checks: Street Sweeper, tests
├── Restrict pushes: No direct commits
└── Require branches be up to date
```

### Branch Naming

```
feature/001-add-monitoring      # New features
fix/002-resolve-deadlock        # Bug fixes
docs/003-update-readme          # Documentation
refactor/004-extract-module     # Refactoring
adr/005-new-decision            # ADR additions
```

### Commit Message Convention

```
type(scope): subject

body (optional)

footer (optional)
```

**Types:**
- `feat`: New feature
- `fix`: Bug fix
- `docs`: Documentation
- `style`: Formatting
- `refactor`: Code restructuring
- `test`: Tests
- `chore`: Maintenance

**Examples:**
```
feat(controltower): add work registry

Implement conflict detection for parallel work.

Closes #123
```

### Workflow Steps

```bash
# 1. Start new feature
git checkout -b feature/123-add-governance

# 2. Make commits
git commit -m "feat(governor): add budget gates"
git commit -m "feat(governor): integrate with factory"

# 3. Push branch
git push -u origin feature/123-add-governance

# 4. Create PR (via GitHub CLI or web)
gh pr create --title "Add governance features" --body "..."

# 5. Wait for checks
# - Street Sweeper health checks
# - Unit tests
# - Integration tests

# 6. Human review and merge
gh pr merge --squash

# 7. Clean up
git branch -d feature/123-add-governance
```

---

## Consequences

### Positive

- Main branch always stable
- Clear review process
- Parallel development supported
- Easy rollback (revert PR)
- Good fit for agent automation

### Negative

- Requires human for final merge
- Branch cleanup discipline needed
- Slightly slower than trunk-based

### Mitigations

- Automated branch cleanup (post-merge)
- GitHub Actions for PR automation
- Branch naming enforced via hooks

---

## Agent Integration

### Factory Ticket → Branch

```python
# factory/git_integration.py
class GitWorkflow:
    def create_feature_branch(self, ticket: Ticket) -> str:
        """Create branch from ticket."""
        branch_name = f"feature/{ticket.id}-{slug(ticket.title)}"
        
        self.run(f"git checkout -b {branch_name}")
        self.run(f"git push -u origin {branch_name}")
        
        return branch_name
    
    def create_pr(self, branch: str, ticket: Ticket) -> str:
        """Create PR for branch."""
        return self.run(f"gh pr create --title '{ticket.title}'")
```

### Automated Checks

```yaml
# .github/workflows/pr-checks.yml
name: PR Checks
on: [pull_request]

jobs:
  health:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - run: python -m streetsweeper sweep quick
      
  tests:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - run: pytest
```

---

## Security Considerations

### Branch Protection

| Setting | Value | Rationale |
|---------|-------|-----------|
| Require PR | Yes | No direct commits |
| Require review | 1 human | Agent output reviewed |
| Require checks | Yes | Automated validation |
| Restrict who can push | Admin only | Prevent bypass |
| Include admins | Yes | Rules apply to all |

### Agent Restrictions

- Agents create branches freely
- Agents open PRs
- **Humans merge to main** (enforced by branch protection)
- GitHub tokens have no merge permissions

---

## Related Documents

- `.github/workflows/` - CI/CD configuration
- `CONTRIBUTING.md` - Contribution guidelines
