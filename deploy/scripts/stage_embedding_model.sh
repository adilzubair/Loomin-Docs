#!/usr/bin/env bash
set -euo pipefail

if [[ $# -ne 1 ]]; then
  echo "Usage: $0 /path/to/all-MiniLM-L6-v2" >&2
  exit 1
fi

SOURCE_DIR="$(cd "$1" && pwd)"
ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TARGET_DIR="$ROOT_DIR/assets/models/embeddings/all-MiniLM-L6-v2"

if [[ ! -f "$SOURCE_DIR/config.json" || ! -f "$SOURCE_DIR/modules.json" ]]; then
  echo "Source directory does not look like a sentence-transformers snapshot: $SOURCE_DIR" >&2
  exit 1
fi

rm -rf "$TARGET_DIR"
mkdir -p "$(dirname "$TARGET_DIR")"
cp -R "$SOURCE_DIR" "$TARGET_DIR"

echo "Staged embedding snapshot into $TARGET_DIR"
