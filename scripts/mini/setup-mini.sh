#!/bin/bash
# M4 Mini Setup Script for Paradise City
#
# Run this on the Mini after first boot to set up the environment.
#
# Usage:
#   curl -fsSL https://raw.githubusercontent.com/idirectships/paradise-city/main/scripts/mini/setup-mini.sh | bash
#   # Or locally:
#   ./setup-mini.sh

set -e

echo "=== M4 Mini Paradise City Setup ==="
echo "Started: $(date)"
echo ""

# Check we're on Apple Silicon
if [[ $(uname -m) != "arm64" ]]; then
    echo "Warning: This script is designed for Apple Silicon (M4 Mini)"
fi

# Install Homebrew if needed
if ! command -v brew &> /dev/null; then
    echo "Installing Homebrew..."
    /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
    eval "$(/opt/homebrew/bin/brew shellenv)"
fi

# Install dependencies
echo "Installing dependencies..."
brew install python@3.11 git jq

# Install uv (Python package manager)
if ! command -v uv &> /dev/null; then
    echo "Installing uv..."
    curl -LsSf https://astral.sh/uv/install.sh | sh
    source "$HOME/.cargo/env"
fi

# Install MLX-LM for Apple Silicon
echo "Installing MLX-LM..."
pip3 install mlx-lm

# Clone repositories
echo "Setting up repositories..."
mkdir -p ~/DEV && cd ~/DEV

if [ ! -d paradise-city ]; then
    git clone https://github.com/idirectships/paradise-city.git
fi

if [ ! -d finance-sentinel ]; then
    echo "Note: Clone finance-sentinel manually if needed"
fi

# Install Ollama for fallback
echo "Installing Ollama..."
if ! command -v ollama &> /dev/null; then
    curl -fsSL https://ollama.com/install.sh | sh
fi

# Pull essential models
echo "Pulling Ollama models..."
ollama pull llama3.2:3b
ollama pull nomic-embed-text

# Download MLX models (this caches them locally)
echo "Downloading MLX models..."
python3 -c "
import mlx_lm
print('Downloading Llama 3.2 3B...')
mlx_lm.load('mlx-community/Llama-3.2-3B-Instruct-4bit')
print('Done!')
"

# Set up Python environments
echo "Setting up Python environments..."
cd ~/DEV/paradise-city && uv sync

# Create required directories
echo "Creating directories..."
mkdir -p ~/.autonomous/paradise-city/postal/{inbox,tracking}
mkdir -p ~/.autonomous/paradise-city/controltower/{decisions,directives,plans}
mkdir -p ~/.autonomous/factory/{tickets,health}
mkdir -p ~/.secrets

# Create secrets file template if it doesn't exist
if [ ! -f ~/.secrets/MASTER_KEYS.env ]; then
    echo "Creating secrets template..."
    cat > ~/.secrets/MASTER_KEYS.env << 'EOF'
# Master API Keys - Fill in your keys
# XAI_API_KEY="your-xai-key-here"
# ANTHROPIC_API_KEY="your-anthropic-key-here"
# GOOGLE_API_KEY="your-google-key-here"
EOF
    chmod 600 ~/.secrets/MASTER_KEYS.env
    echo "Note: Edit ~/.secrets/MASTER_KEYS.env to add your API keys"
fi

# Verify installation
echo ""
echo "=== Verification ==="
echo "Python: $(python3 --version)"
echo "uv: $(uv --version)"
echo "Ollama: $(ollama --version 2>/dev/null || echo 'Not running')"
echo "MLX available: $(python3 -c 'import mlx_lm; print("Yes")' 2>/dev/null || echo 'No')"

# Test Paradise City import
cd ~/DEV/paradise-city
echo "Paradise City: $(uv run python -c 'from embassy.mlx import MLX_AVAILABLE; print("MLX=" + str(MLX_AVAILABLE))' 2>/dev/null || echo 'Import failed')"

echo ""
echo "=== Setup Complete ==="
echo "Finished: $(date)"
echo ""
echo "Next steps:"
echo "1. Edit ~/.secrets/MASTER_KEYS.env to add API keys"
echo "2. Start Ollama: ollama serve"
echo "3. Test: cd ~/DEV/paradise-city && uv run python -m port.mlx_client --health"
