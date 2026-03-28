#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
RPM_DIR="$ROOT_DIR/assets/rhel9-rpms"
IMAGE_DIR="$ROOT_DIR/assets/images"
MODEL_DIR="$ROOT_DIR/assets/models"

REQUIRED_RPM_PATTERNS=(
  "containerd.io-*.rpm"
  "docker-ce-*.rpm"
  "docker-ce-cli-*.rpm"
  "docker-buildx-plugin-*.rpm"
  "docker-compose-plugin-*.rpm"
)

REQUIRED_IMAGE_TARS=(
  "loomin-docs-frontend_offline.tar"
  "loomin-docs-backend_offline.tar"
  "ollama_ollama_offline.tar"
)

require_file() {
  local path="$1"
  if [[ ! -e "$path" ]]; then
    echo "Missing required path: $path" >&2
    exit 1
  fi
}

require_glob() {
  local base_dir="$1"
  local pattern="$2"
  shopt -s nullglob
  local matches=("$base_dir"/$pattern)
  shopt -u nullglob
  if [[ ${#matches[@]} -eq 0 ]]; then
    echo "Missing required files matching '$pattern' in $base_dir" >&2
    exit 1
  fi
}

verify_disk_space() {
  local required_kb
  local available_kb
  required_kb="$(du -sk "$IMAGE_DIR" "$MODEL_DIR" | awk '{sum += $1} END {print sum + 4194304}')"
  available_kb="$(df -Pk "$ROOT_DIR" | awk 'NR==2 {print $4}')"
  if (( available_kb < required_kb )); then
    echo "Not enough disk space for bootstrap. Need approximately $(( required_kb / 1024 / 1024 )) GB free, found $(( available_kb / 1024 / 1024 )) GB." >&2
    exit 1
  fi
}

verify_offline_assets() {
  echo "[1/7] Verifying offline assets"
  require_file "$RPM_DIR"
  require_file "$IMAGE_DIR"
  require_file "$MODEL_DIR/modelfiles"
  require_file "$MODEL_DIR/embeddings/all-MiniLM-L6-v2"
  require_file "$MODEL_DIR/blobs/Llama-3.1-8B-Instruct-Q3_K_M.gguf"
  require_file "$MODEL_DIR/blobs/Mistral-7B-Instruct-v0.3-Q4_K_M.gguf"
  require_file "$MODEL_DIR/modelfiles/loomin-llama3.Modelfile"
  require_file "$MODEL_DIR/modelfiles/loomin-mistral.Modelfile"
  local rpm_pattern
  for rpm_pattern in "${REQUIRED_RPM_PATTERNS[@]}"; do
    require_glob "$RPM_DIR" "$rpm_pattern"
  done
  local image_tar
  for image_tar in "${REQUIRED_IMAGE_TARS[@]}"; do
    require_file "$IMAGE_DIR/$image_tar"
  done
  verify_disk_space
}

verify_checksums() {
  echo "[2/7] Verifying RPM checksums"
  require_file "$RPM_DIR/CHECKSUMS.sha256"
  (
    cd "$RPM_DIR"
    sha256sum --check CHECKSUMS.sha256
  )
}

install_docker_rpms() {
  echo "[3/7] Installing Docker RPMs from $RPM_DIR"
  sudo dnf install -y "$RPM_DIR"/*.rpm
  sudo systemctl enable --now docker
  local attempts=0
  until docker info >/dev/null 2>&1; do
    attempts=$((attempts + 1))
    if [[ $attempts -gt 30 ]]; then
      echo "Docker did not become ready in time" >&2
      exit 1
    fi
    sleep 2
  done
  docker compose version >/dev/null
}

load_images() {
  echo "[4/7] Loading container images"
  local image_tar
  for image_tar in "${REQUIRED_IMAGE_TARS[@]}"; do
    local image_path="$IMAGE_DIR/$image_tar"
    echo "  -> docker load -i $(basename "$image_path")"
    docker load -i "$image_path"
  done
  docker image inspect loomin-docs-frontend:offline >/dev/null
  docker image inspect loomin-docs-backend:offline >/dev/null
  docker image inspect ollama/ollama:offline >/dev/null
}

start_stack() {
  echo "[5/7] Starting Loomin-Docs services"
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

wait_for_backend() {
  echo "Waiting for backend health endpoint"
  local attempts=0
  until curl --fail --silent http://localhost:8000/api/health >/dev/null 2>&1; do
    attempts=$((attempts + 1))
    if [[ $attempts -gt 30 ]]; then
      echo "Backend did not become ready in time" >&2
      exit 1
    fi
    sleep 2
  done
}

seed_models() {
  echo "[6/7] Seeding local Ollama models"
  require_file "$MODEL_DIR/modelfiles"
  wait_for_ollama
  for modelfile in "$MODEL_DIR"/modelfiles/*.Modelfile; do
    local name
    name="$(basename "$modelfile" .Modelfile)"
    echo "  -> creating model $name"
    docker exec loomin-docs-ollama ollama create "$name" -f "/models/modelfiles/$(basename "$modelfile")"
  done
  docker exec loomin-docs-ollama ollama list | grep -q "loomin-llama3"
  docker exec loomin-docs-ollama ollama list | grep -q "loomin-mistral"
}

verify_backend_embedding_path() {
  echo "Verifying backend embedding assets are mounted"
  docker exec loomin-docs-backend test -d /models/embeddings/all-MiniLM-L6-v2
}

smoke_test() {
  echo "[7/7] Running post-start smoke test"
  wait_for_backend
  verify_backend_embedding_path
  local models_json
  models_json="$(curl --fail --silent http://localhost:8000/api/models)"
  grep -q '"key":"llama3"' <<<"$models_json"
  grep -q '"key":"mistral"' <<<"$models_json"
  grep -q '"resolved_model":"loomin-llama3' <<<"$models_json"
  grep -q '"resolved_model":"loomin-mistral' <<<"$models_json"
  curl --fail --silent http://localhost:5173 >/dev/null
  echo "Loomin-Docs is ready at http://localhost:5173"
}

verify_offline_assets
install_docker_rpms
verify_checksums
load_images
start_stack
seed_models
smoke_test
