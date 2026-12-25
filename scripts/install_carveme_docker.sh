#!/usr/bin/env bash
#
# Install and configure CarveMe via Docker
#
# Usage: ./scripts/install_carveme_docker.sh
#
# This script provides CarveMe functionality through Docker containers,
# avoiding the need for local installation with SCIP/CPLEX solvers.
#

set -euo pipefail

echo "=== CarveMe Docker Installation ==="
echo ""

# Check Docker availability
if ! command -v docker &> /dev/null; then
    echo "❌ Docker not found. Please install Docker Desktop:"
    echo "   https://www.docker.com/products/docker-desktop"
    exit 1
fi

# Check Docker daemon
if ! docker info &> /dev/null; then
    echo "❌ Docker daemon not running. Please start Docker Desktop."
    exit 1
fi

echo "✓ Docker is available and running"
echo ""

# Try multiple CarveMe Docker image sources
DOCKER_IMAGES=(
    "quay.io/biocontainers/carveme:latest"
    "quay.io/biocontainers/carveme:1.6.0"
    "wangxiugong/carveme:latest"
)

DOCKER_IMAGE=""
for img in "${DOCKER_IMAGES[@]}"; do
    echo "Trying to pull: $img"
    if docker pull "$img" 2>&1 | grep -q "Downloaded\|already exists\|up to date"; then
        DOCKER_IMAGE="$img"
        echo "✓ Successfully pulled: $DOCKER_IMAGE"
        break
    fi
done

if [ -z "$DOCKER_IMAGE" ]; then
    echo ""
    echo "⚠️  Unable to pull CarveMe Docker image from standard repositories."
    echo ""
    echo "Options:"
    echo "1. Build custom Docker image (requires Dockerfile)"
    echo "2. Use conda installation: conda install -c bioconda carveme"
    echo "3. Try alternative tools: ModelSEED, gapseq"
    echo ""
    exit 1
fi

echo ""
echo "=== Testing CarveMe Docker Image ==="

# Test CarveMe command
if docker run --rm "$DOCKER_IMAGE" carve --help &> /dev/null; then
    echo "✓ CarveMe command accessible in container"
else
    echo "❌ CarveMe command failed in container"
    exit 1
fi

echo ""
echo "=== Installation Summary ==="
echo "Docker Image: $DOCKER_IMAGE"
echo "CarveMe Version: $(docker run --rm "$DOCKER_IMAGE" carve --version 2>&1 || echo 'unknown')"
echo ""
echo "To use CarveMe with Docker:"
echo "  docker run --rm -v \$(pwd):/data $DOCKER_IMAGE carve /data/genome.fasta -o /data/model.xml"
echo ""
echo "Or use the Python wrapper in src/microgrowagents/utils/docker_carveme.py"
echo ""
echo "✅ Installation complete!"
