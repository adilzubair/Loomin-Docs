#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

for modelfile in "$ROOT_DIR"/assets/models/modelfiles/*.Modelfile; do
  name="$(basename "$modelfile" .Modelfile)"
  docker exec loomin-docs-ollama ollama create "$name" -f "/models/modelfiles/$(basename "$modelfile")"
done
