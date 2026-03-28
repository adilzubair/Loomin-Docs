#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
RPM_DIR="$ROOT_DIR/assets/rhel9-rpms"
IMAGE_DIR="$ROOT_DIR/assets/images"
MODEL_DIR="$ROOT_DIR/assets/models"

require_file() {
  local path="$1"
  if [[ ! -e "$path" ]]; then
    echo "Missing required path: $path" >&2
    exit 1
  fi
}

verify_offline_assets() {
  echo "[1/6] Verifying offline model assets"
  require_file "$MODEL_DIR/modelfiles"
  require_file "$MODEL_DIR/embeddings/all-MiniLM-L6-v2"
  require_file "$MODEL_DIR/blobs/Llama-3.1-8B-Instruct-Q3_K_M.gguf"
  require_file "$MODEL_DIR/blobs/Mistral-7B-Instruct-v0.3-Q4_K_M.gguf"
  require_file "$MODEL_DIR/modelfiles/loomin-llama3.Modelfile"
  require_file "$MODEL_DIR/modelfiles/loomin-mistral.Modelfile"
}

install_docker_rpms() {
  echo "[2/6] Installing Docker RPMs from $RPM_DIR"
  require_file "$RPM_DIR"
  sudo dnf install -y "$RPM_DIR"/*.rpm
  sudo systemctl enable --now docker
}

verify_checksums() {
  if [[ -f "$RPM_DIR/CHECKSUMS.sha256" ]]; then
    echo "[3/6] Verifying RPM checksums"
    (
      cd "$RPM_DIR"
      sha256sum --check CHECKSUMS.sha256
    )
  else
    echo "[3/6] Skipping checksum verification because CHECKSUMS.sha256 is not present"
  fi
}

load_images() {
  echo "[4/6] Loading container images"
  require_file "$IMAGE_DIR"
  shopt -s nullglob
  local images=("$IMAGE_DIR"/*.tar)
  if [[ ${#images[@]} -eq 0 ]]; then
    echo "No image tarballs found in $IMAGE_DIR" >&2
    exit 1
  fi
  for image_path in "${images[@]}"; do
    echo "  -> docker load -i $(basename "$image_path")"
    docker load -i "$image_path"
  done
}

start_stack() {
  echo "[5/6] Starting Loomin-Docs services"
  docker compose -f "$ROOT_DIR/docker-compose.yml" up -d
}

wait_for_ollama() {
  echo "Waiting for Ollama to accept local requests"
  local attempts=0
  until docker exec loomin-docs-ollama ollama list >/dev/null 2>&1; do
    attempts=$((attempts + 1))
    if [[ $attempts -gt 30 ]]; then
      echo "Ollama did not become ready in time" >&2
      exit 1
    fi
    sleep 2
  done
}

seed_models() {
  echo "[6/6] Seeding local Ollama models"
  require_file "$MODEL_DIR/modelfiles"
  wait_for_ollama
  for modelfile in "$MODEL_DIR"/modelfiles/*.Modelfile; do
    local name
    name="$(basename "$modelfile" .Modelfile)"
    echo "  -> creating model $name"
    docker exec loomin-docs-ollama ollama create "$name" -f "/models/modelfiles/$(basename "$modelfile")"
  done
}

verify_backend_embedding_path() {
  echo "Verifying backend embedding assets are mounted"
  docker exec loomin-docs-backend test -d /models/embeddings/all-MiniLM-L6-v2
}

smoke_test() {
  echo "Running post-start smoke test"
  verify_backend_embedding_path
  curl --fail --silent http://localhost:8000/api/health >/dev/null
  echo "Loomin-Docs is ready at http://localhost:5173"
}

verify_offline_assets
install_docker_rpms
verify_checksums
load_images
start_stack
seed_models
smoke_test
