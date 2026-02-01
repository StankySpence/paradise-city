# First Principles Design

## Objective
Strip away assumptions and conventions to rebuild solutions from fundamental truths, avoiding inherited constraints that may no longer apply.

## Thinking Patterns
- Question every assumption
- Identify fundamental truths that cannot be disputed
- Rebuild from these axioms only
- Ignore "how it's always been done"
- Validate each design decision against principles

## When to Use
- Designing new systems from scratch
- Challenging legacy approaches
- When incremental improvement isn't enough
- Disruptive innovation
- Simplifying overly complex systems

## Example Application
**Challenge:** Design a user authentication system

**Conventional Approach:** Username + password + session cookies

**First Principles Analysis:**

**Fundamental Truths:**
1. We need to verify identity (who are you?)
2. We need to maintain state (are you still you?)
3. We need to protect against impersonation
4. Users have limited memory capacity

**Rebuild from Principles:**
- Truth 1: Identity can be verified many ways (biometrics, possession, knowledge)
- Truth 2: State can be stateless (tokens) or stateful (sessions)
- Truth 3: Protection requires something hard to steal/guess
- Truth 4: Passwords are a poor fit for human memory

**First Principles Design:**
- Passwordless authentication (magic links, passkeys)
- Device-based identity (something you have)
- Short-lived tokens (limit damage from theft)
- Biometric confirmation for sensitive actions

**Result:** More secure AND better UX by questioning password assumption.
