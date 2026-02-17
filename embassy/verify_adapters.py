#!/usr/bin/env python3
"""Verify that Grok and MLX adapters properly extend EmbassyAdapter."""

import sys

from embassy.base import EmbassyAdapter
from embassy.grok.adapter import GrokAdapter
from embassy.mlx.adapter import MLXAdapter


def verify_adapter(adapter_class, name):
    """Verify adapter implements all required methods."""
    errors = []

    # Check inheritance
    if not issubclass(adapter_class, EmbassyAdapter):
        errors.append(f"{name} does not extend EmbassyAdapter")
        return errors

    # Check required abstract methods
    required_methods = ["execute", "health_check", "get_models", "estimate_cost"]
    for method_name in required_methods:
        if not hasattr(adapter_class, method_name):
            errors.append(f"{name} missing method: {method_name}")
        elif not callable(getattr(adapter_class, method_name)):
            errors.append(f"{name}.{method_name} is not callable")

    # Check optional overrides
    optional_methods = ["execute_stream", "capabilities"]
    for method_name in optional_methods:
        if not hasattr(adapter_class, method_name):
            print(f"  Warning: {name} does not override {method_name}")

    # Check class attributes
    if not hasattr(adapter_class, "provider_name"):
        errors.append(f"{name} missing class attribute: provider_name")
    if not hasattr(adapter_class, "provider_type"):
        errors.append(f"{name} missing class attribute: provider_type")

    return errors


def main():
    print("Verifying Embassy Adapters...")
    print("=" * 60)

    all_errors = []

    # Verify GrokAdapter
    print("\n1. GrokAdapter")
    print("-" * 60)
    grok_errors = verify_adapter(GrokAdapter, "GrokAdapter")
    if grok_errors:
        all_errors.extend(grok_errors)
        for error in grok_errors:
            print(f"  ❌ {error}")
    else:
        print("  ✅ All checks passed")
        print(f"  Provider: {GrokAdapter.provider_name}")
        print(f"  Type: {GrokAdapter.provider_type.value}")

    # Verify MLXAdapter
    print("\n2. MLXAdapter")
    print("-" * 60)
    mlx_errors = verify_adapter(MLXAdapter, "MLXAdapter")
    if mlx_errors:
        all_errors.extend(mlx_errors)
        for error in mlx_errors:
            print(f"  ❌ {error}")
    else:
        print("  ✅ All checks passed")
        print(f"  Provider: {MLXAdapter.provider_name}")
        print(f"  Type: {MLXAdapter.provider_type.value}")

    # Summary
    print("\n" + "=" * 60)
    if all_errors:
        print(f"❌ FAILED: {len(all_errors)} error(s) found")
        return 1
    else:
        print("✅ SUCCESS: All adapters properly extend EmbassyAdapter")
        return 0


if __name__ == "__main__":
    sys.exit(main())
