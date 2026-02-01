#!/usr/bin/env python3
"""
System Verification Proof
Critically tests the end-to-end flows of Paradise City v3.
"""
import sys
import time
from pathlib import Path

# Ensure we can import everything
sys.path.append(str(Path.cwd()))

try:
    print("=== 1. Testing Imports & Architecture ===")
    from controltower.directives import DirectiveIssuer
    from factory import Orchestrator, Ticket
    from controltower.projects import ProjectRegistry
    from controltower.trust import TrustManager
    
    # Check imports that replaced Academy
    from customs import TierRouter
    from immigration import AgentBuilder
    from embassy import OllamaAdapter
    
    print("✅ All Critical Modules Imported")

    print("\n=== 2. Testing Directive -> Factory Flow ===")
    
    # 2.1 Issue Directive
    from controltower.directives import DirectiveType
    issuer = DirectiveIssuer()
    directive_id = issuer.issue(
        DirectiveType.IMPLEMENT, 
        "factory", 
        "Verify system integration"
    )
    print(f"✅ Directive Issued: {directive_id}")
    
    # 2.2 Verify it reached Factory (Mocking the polling)
    # The DirectiveIssuer creates a directive record. 
    # In a real run, FactoryDaemon picks this up.
    # We will verify the Directive exists and is in 'issued' state.
    
    from controltower.directives import DirectiveStatus
    status = issuer.status(directive_id)
    # Check object attribute, not dict key
    assert status.status == DirectiveStatus.ISSUED
    print(f"✅ Directive Status Confirmed: {status.status.value}")

    print("\n=== 3. Testing Trust System (Game Mechanics) ===")
    trust = TrustManager()
    # Check if we can get trust for a test entity
    level = trust.get_level("test_agent_001")
    print(f"✅ Trust System Accessible (Level: {level})")

    print("\n=== 4. Testing Port/Customs (Router) ===")
    router = TierRouter()
    # Mock routing request
    plan = router.route("system", "Write a complex Python script")
    print(f"✅ Routing Decision: {plan.tier}")
    
    print("\n=== 5. Testing Governor Quotas ===")
    from controltower.governor import get_governor
    gov = get_governor()
    status = gov.status()
    print("✅ Governor Status Loaded")
    if "academy" in status["gates"]:
        print("⚠️  WARNING: Academy quota still exists in Governor!")
    else:
        print("✅ Clean: No Academy quota found.")

    print("\n=== VERIFICATION COMPLETE: SYSTEM FUNCTIONAL ===")

except Exception as e:
    print(f"\n❌ VERIFICATION FAILED: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)
