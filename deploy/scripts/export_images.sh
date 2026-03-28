#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
IMAGE_DIR="$ROOT_DIR/assets/images"
TARGET_PLATFORM="${TARGET_PLATFORM:-linux/amd64}"

mkdir -p "$IMAGE_DIR"

docker image inspect loomin-docs-frontend:offline >/dev/null
docker image inspect loomin-docs-backend:offline >/dev/null
docker image inspect ollama/ollama:offline >/dev/null

docker image save --platform "$TARGET_PLATFORM" \
  -o "$IMAGE_DIR/loomin-docs-frontend_offline.tar" \
  loomin-docs-frontend:offline
docker image save --platform "$TARGET_PLATFORM" \
  -o "$IMAGE_DIR/loomin-docs-backend_offline.tar" \
  loomin-docs-backend:offline
docker image save --platform "$TARGET_PLATFORM" \
  -o "$IMAGE_DIR/ollama_ollama_offline.tar" \
  ollama/ollama:offline

cat <<'EOF' > "$IMAGE_DIR/manifest.txt"
loomin-docs-frontend:offline -> loomin-docs-frontend_offline.tar
loomin-docs-backend:offline -> loomin-docs-backend_offline.tar
ollama/ollama:offline -> ollama_ollama_offline.tar
EOF

echo "Exported image tarballs into $IMAGE_DIR"
