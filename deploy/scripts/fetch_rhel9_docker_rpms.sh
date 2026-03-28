#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
RPM_DIR="$ROOT_DIR/assets/rhel9-rpms"
BASE_URL="https://download.docker.com/linux/rhel/9/x86_64/stable/Packages"

RPM_FILES=(
  "containerd.io-2.2.1-1.el9.x86_64.rpm"
  "docker-ce-29.3.0-1.el9.x86_64.rpm"
  "docker-ce-cli-29.3.0-1.el9.x86_64.rpm"
  "docker-buildx-plugin-0.31.1-1.el9.x86_64.rpm"
  "docker-compose-plugin-5.1.0-1.el9.x86_64.rpm"
)

mkdir -p "$RPM_DIR"

for rpm in "${RPM_FILES[@]}"; do
  echo "Downloading $rpm"
  curl -fL "$BASE_URL/$rpm" -o "$RPM_DIR/$rpm"
done

(
  cd "$RPM_DIR"
  sha256sum "${RPM_FILES[@]}" > CHECKSUMS.sha256
)

echo "Staged Docker RPMs in $RPM_DIR"
