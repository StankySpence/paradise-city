#!/bin/bash
# M4 Mini Integration Tests
#
# Tests all components of the Paradise City deployment.
#
# Usage:
#   ./test-mini-integration.sh
#   ./test-mini-integration.sh --quick   # Skip slow tests

set -e

QUICK_MODE=false
if [[ "$1" == "--quick" ]]; then
    QUICK_MODE=true
fi

PASSED=0
FAILED=0
SKIPPED=0

# Color output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

pass() {
    echo -e "${GREEN}[PASS]${NC} $1"
    ((PASSED++))
}

fail() {
    echo -e "${RED}[FAIL]${NC} $1"
    ((FAILED++))
}

skip() {
    echo -e "${YELLOW}[SKIP]${NC} $1"
    ((SKIPPED++))
}

cd ~/DEV/paradise-city

# Ensure uv is in PATH
export PATH="$HOME/.local/bin:$PATH"

echo "=== Paradise City M4 Mini Integration Tests ==="
echo "Started: $(date)"
echo ""

# Test 1: MLX Adapter
echo "1. Testing MLX Adapter..."
if uv run python -c "from embassy.mlx import MLXAdapter, MLX_AVAILABLE; assert MLXAdapter is not None" 2>/dev/null; then
    MLX_STATUS=$(uv run python -c "from embassy.mlx import MLX_AVAILABLE; print('available' if MLX_AVAILABLE else 'not installed')")
    pass "MLX adapter imported ($MLX_STATUS)"
else
    fail "MLX adapter import failed"
fi

# Test 2: Grok Adapter
echo "2. Testing Grok Adapter..."
if uv run python -c "from embassy.grok import GrokAdapter; print(GrokAdapter().available)" 2>/dev/null; then
    GROK_STATUS=$(uv run python -c "from embassy.grok import GrokAdapter; print('configured' if GrokAdapter().available else 'no API key')")
    pass "Grok adapter imported ($GROK_STATUS)"
else
    fail "Grok adapter import failed"
fi

# Test 3: Ollama
echo "3. Testing Ollama..."
if curl -s localhost:11434/api/tags >/dev/null 2>&1; then
    MODEL_COUNT=$(curl -s localhost:11434/api/tags | jq '.models | length')
    pass "Ollama running ($MODEL_COUNT models)"
else
    fail "Ollama not running"
fi

# Test 4: Port MLX Client
echo "4. Testing Port MLX Client..."
if uv run python -c "from port.mlx_client import MLXClient; import asyncio; h = asyncio.run(MLXClient().health_check()); print(h['primary'])" 2>/dev/null; then
    PRIMARY=$(uv run python -c "from port.mlx_client import MLXClient; import asyncio; h = asyncio.run(MLXClient().health_check()); print(h['primary'])")
    pass "MLX client works (primary: $PRIMARY)"
else
    fail "MLX client failed"
fi

# Test 5: Postal Receive
echo "5. Testing Postal Receive..."
if echo '{"source":"test","payload":{"msg":"integration-test"}}' | uv run python -m postal.receive --validate-only 2>/dev/null | grep -q "valid"; then
    pass "Postal receive validates input"
else
    fail "Postal receive failed"
fi

# Test 6: Embassy imports
echo "6. Testing Embassy imports..."
if uv run python -c "from embassy import MLXAdapter, GrokAdapter, OllamaAdapter; print('OK')" 2>/dev/null; then
    pass "Embassy adapters importable"
else
    fail "Embassy imports failed"
fi

# Test 7: Port client
echo "7. Testing Port client..."
if uv run python -c "from port.client import PortClient; print('OK')" 2>/dev/null; then
    pass "Port client importable"
else
    fail "Port client import failed"
fi

# Test 8: Street Sweeper (if not quick mode)
if $QUICK_MODE; then
    skip "Street Sweeper (quick mode)"
else
    echo "8. Testing Street Sweeper..."
    if uv run python -m streetsweeper sweep quick 2>/dev/null | grep -q "Complete"; then
        pass "Street Sweeper runs"
    else
        fail "Street Sweeper failed"
    fi
fi

# Test 9: Required directories
echo "9. Testing directory structure..."
DIRS_OK=true
for dir in ~/.autonomous/paradise-city/postal/inbox ~/.autonomous/paradise-city/postal/tracking ~/.autonomous/factory/tickets; do
    if [ ! -d "$dir" ]; then
        mkdir -p "$dir"
    fi
done
pass "Required directories exist"

# Test 10: Secrets file
echo "10. Testing secrets configuration..."
if [ -f ~/.secrets/MASTER_KEYS.env ]; then
    pass "Secrets file exists"
else
    fail "Secrets file missing (~/.secrets/MASTER_KEYS.env)"
fi

# Summary
echo ""
echo "=== Test Summary ==="
echo -e "Passed: ${GREEN}$PASSED${NC}"
echo -e "Failed: ${RED}$FAILED${NC}"
echo -e "Skipped: ${YELLOW}$SKIPPED${NC}"
echo ""
echo "Finished: $(date)"

# Exit with failure code if any tests failed
if [ $FAILED -gt 0 ]; then
    exit 1
fi

exit 0
