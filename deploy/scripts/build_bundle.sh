#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
OUTPUT_DIR="$ROOT_DIR/output/loomin-docs-bootstrap"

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
