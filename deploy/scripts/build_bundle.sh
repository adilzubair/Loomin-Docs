#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ARCHIVE_PATH="$ROOT_DIR/output/loomin-docs-bootstrap.tar.gz"
STAGE_DIR="$ROOT_DIR/output/.bundle-stage"
PAYLOAD_DIR="$STAGE_DIR/loomin-docs-bootstrap"

require_file() {
  local path="$1"
  if [[ ! -e "$path" ]]; then
    echo "Missing required path: $path" >&2
    exit 1
  fi
}

require_file "$ROOT_DIR/assets/images/loomin-docs-frontend_offline.tar"
require_file "$ROOT_DIR/assets/images/loomin-docs-backend_offline.tar"
require_file "$ROOT_DIR/assets/images/ollama_ollama_offline.tar"
require_file "$ROOT_DIR/assets/models/blobs/Llama-3.1-8B-Instruct-Q3_K_M.gguf"
require_file "$ROOT_DIR/assets/models/blobs/Mistral-7B-Instruct-v0.3-Q4_K_M.gguf"
require_file "$ROOT_DIR/assets/models/embeddings/all-MiniLM-L6-v2"
require_file "$ROOT_DIR/assets/rhel9-rpms/CHECKSUMS.sha256"

mkdir -p "$ROOT_DIR/output"
rm -f "$ARCHIVE_PATH"
rm -rf "$STAGE_DIR"
mkdir -p "$PAYLOAD_DIR"

ln -s "$ROOT_DIR/setup.sh" "$PAYLOAD_DIR/setup.sh"
ln -s "$ROOT_DIR/docker-compose.yml" "$PAYLOAD_DIR/docker-compose.yml"
ln -s "$ROOT_DIR/assets" "$PAYLOAD_DIR/assets"
ln -s "$ROOT_DIR/docker" "$PAYLOAD_DIR/docker"
ln -s "$ROOT_DIR/README.md" "$PAYLOAD_DIR/README.md"
ln -s "$ROOT_DIR/ARCHITECTURE.md" "$PAYLOAD_DIR/ARCHITECTURE.md"

tar -czh -f "$ARCHIVE_PATH" -C "$STAGE_DIR" loomin-docs-bootstrap
rm -rf "$STAGE_DIR"

echo "Created $ARCHIVE_PATH"
