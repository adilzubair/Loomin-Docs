#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
MODEL_NAME="${1:-loomin-llama3}"
GGUF_PATH="$ROOT_DIR/assets/models/blobs/Llama-3.1-8B-Instruct-Q3_K_M.gguf"
TEMPFILE="$(mktemp)"

cleanup() {
  rm -f "$TEMPFILE"
}
trap cleanup EXIT

if [[ ! -f "$GGUF_PATH" ]]; then
  echo "Missing GGUF file: $GGUF_PATH" >&2
  exit 1
fi

cat >"$TEMPFILE" <<EOF
FROM $GGUF_PATH

TEMPLATE """{{ if .System }}<|start_header_id|>system<|end_header_id|>
{{ .System }}<|eot_id|>{{ end }}{{ if .Prompt }}<|start_header_id|>user<|end_header_id|>
{{ .Prompt }}<|eot_id|>{{ end }}<|start_header_id|>assistant<|end_header_id|>
"""

SYSTEM """
You are Loomin-Docs, a grounded assistant for a collaborative editor.
Use only the supplied document and retrieved snippets.
If the answer is not supported by the supplied context, say so directly.
"""
EOF

echo "Creating local Ollama alias '$MODEL_NAME' from:"
echo "  $GGUF_PATH"
ollama create "$MODEL_NAME" -f "$TEMPFILE"
