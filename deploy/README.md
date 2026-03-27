# Loomin-Docs Offline Deployment

## Contents

- `setup.sh`: installs Docker from local RPMs, loads prebuilt images, starts the stack, and seeds Ollama models
- `docker-compose.yml`: runs the frontend, backend, and Ollama services
- `assets/rhel9-rpms/`: local Docker RPMs and checksum manifest
- `assets/images/`: pre-exported Docker image tarballs
- `assets/models/`: GGUF files and Modelfiles for local Ollama model creation
- `scripts/build_bundle.sh`: assembles the final bootstrap archive

## Prep Checklist

1. Place the required RHEL 9 Docker RPMs in `assets/rhel9-rpms/`.
2. Place the exported image tarballs in `assets/images/`.
3. Place the GGUF files in `assets/models/blobs/`.
4. Review or update the Modelfiles in `assets/models/modelfiles/`.
5. Run `scripts/build_bundle.sh` to create `output/loomin-docs-bootstrap.tar.gz`.

## Clean VM Install

1. Copy the bootstrap archive to the target RHEL 9 machine.
2. Extract it.
3. Run `chmod +x setup.sh`.
4. Run `./setup.sh`.
5. Open `http://localhost:5173`.
