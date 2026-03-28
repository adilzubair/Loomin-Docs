#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
OUTPUT_DIR="$ROOT_DIR/output/loomin-docs-bootstrap"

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

rm -rf "$OUTPUT_DIR"
mkdir -p "$OUTPUT_DIR"

cp "$ROOT_DIR/setup.sh" "$OUTPUT_DIR/setup.sh"
cp "$ROOT_DIR/docker-compose.yml" "$OUTPUT_DIR/docker-compose.yml"
cp -R "$ROOT_DIR/assets" "$OUTPUT_DIR/assets"
cp -R "$ROOT_DIR/docker" "$OUTPUT_DIR/docker"
cp "$ROOT_DIR/README.md" "$OUTPUT_DIR/README.md"
cp "$ROOT_DIR/ARCHITECTURE.md" "$OUTPUT_DIR/ARCHITECTURE.md"

tar -czf "$ROOT_DIR/output/loomin-docs-bootstrap.tar.gz" -C "$ROOT_DIR/output" loomin-docs-bootstrap
echo "Created $ROOT_DIR/output/loomin-docs-bootstrap.tar.gz"
