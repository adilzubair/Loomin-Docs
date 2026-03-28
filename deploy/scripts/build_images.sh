#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

echo "Building loomin-docs-backend:offline"
DOCKER_BUILDKIT=1 docker build --progress=plain \
  -t loomin-docs-backend:offline \
  -f "$ROOT_DIR/docker/backend.Dockerfile" \
  "$ROOT_DIR/.."

echo "Building loomin-docs-frontend:offline"
DOCKER_BUILDKIT=1 docker build --progress=plain \
  -t loomin-docs-frontend:offline \
  -f "$ROOT_DIR/docker/frontend.Dockerfile" \
  "$ROOT_DIR/.."

if docker image inspect ollama/ollama:latest >/dev/null 2>&1; then
  echo "Tagging ollama/ollama:latest as ollama/ollama:offline"
  docker tag ollama/ollama:latest ollama/ollama:offline
else
  echo "Missing local image ollama/ollama:latest" >&2
  echo "Pull it while online, then re-run this script:" >&2
  echo "  docker pull ollama/ollama:latest" >&2
  exit 1
fi

echo "Offline images are ready:"
echo "  - loomin-docs-backend:offline"
echo "  - loomin-docs-frontend:offline"
echo "  - ollama/ollama:offline"
