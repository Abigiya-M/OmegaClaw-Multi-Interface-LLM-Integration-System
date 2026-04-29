#!/usr/bin/env bash
# OmegaClaw Quick Start Script for Ubuntu
# One-liner setup for the impatient
# Usage: bash quick_start.sh

set -e

echo "╔════════════════════════════════════════╗"
echo "║   OmegaClaw CPU + Ollama Setup         ║"
echo "║   Ubuntu 22.04 LTS Quick Start         ║"
echo "╚════════════════════════════════════════╝"
echo ""

# Check prerequisites
echo "[1/7] Checking prerequisites..."
command -v git >/dev/null || (echo "ERROR: git not installed"; exit 1)
command -v python3 >/dev/null || (echo "ERROR: python3 not installed"; exit 1)
RAM=$(free -g | awk '/^Mem:/{print $2}')
if [ "$RAM" -lt 12 ]; then
    echo "WARNING: Only ${RAM}GB RAM detected (need 12GB+)"
fi
echo "✓ Prerequisites OK"
echo ""

# Install Ollama
echo "[2/7] Installing Ollama..."
if ! command -v ollama >/dev/null; then
    curl -fsSL https://ollama.ai/install.sh | sh
else
    echo "✓ Ollama already installed"
fi
echo ""

# Pull model
echo "[3/7] Downloading Phi-3.5 Mini (~3GB)..."
ollama pull phi:3.5-mini-4k-instruct &
OLLAMA_PID=$!
echo "✓ Model download started (running in background)"
echo ""

# Clone repos
echo "[4/7] Cloning repositories..."
if [ ! -d "PeTTa" ]; then
    git clone https://github.com/trueagi-io/PeTTa
fi
cd PeTTa
mkdir -p repos
if [ ! -d "repos/OmegaClaw-Core" ]; then
    git clone https://github.com/asi-alliance/OmegaClaw-Core.git repos/OmegaClaw-Core
fi
if [ ! -d "repos/petta_lib_chromadb" ]; then
    git clone https://github.com/patham9/petta_lib_chromadb.git repos/petta_lib_chromadb
fi
echo "✓ Repositories cloned"
echo ""

# Setup Python
echo "[5/7] Setting up Python environment..."
python3 -m venv .venv
source .venv/bin/activate
pip install -q --upgrade pip
pip install -q --index-url https://download.pytorch.org/whl/cpu torch
pip install -q -r ./repos/OmegaClaw-Core/requirements.txt
pip install -q ollama requests fastapi uvicorn websockets rich
echo "✓ Python environment ready"
echo ""

# Wait for model download
echo "[6/7] Waiting for model download to complete..."
wait $OLLAMA_PID
ollama list
echo "✓ Model ready"
echo ""

# Provide next steps
echo "[7/7] Setup complete!"
echo ""
echo "╔════════════════════════════════════════╗"
echo "║        Next Steps                      ║"
echo "╚════════════════════════════════════════╝"
echo ""
echo "Terminal 1 - Start Ollama:"
echo "  ollama serve"
echo ""
echo "Terminal 2 - Start Web Dashboard:"
echo "  cd PeTTa"
echo "  source .venv/bin/activate"
echo "  python3 repos/OmegaClaw-Core/omegaclaw_web_api.py --port 8000"
echo ""
echo "Then visit: http://localhost:8000"
echo ""
echo "Or for full IRC agent, see: SETUP_GUIDE_CPU.md"
echo ""
