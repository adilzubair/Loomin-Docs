# Loomin-Docs Offline Deployment

## Contents

- `setup.sh`: installs Docker from local RPMs, loads prebuilt images, starts the stack, and seeds Ollama models
- `docker-compose.yml`: runs the frontend, backend, and Ollama services
- `assets/rhel9-rpms/`: local Docker RPMs and checksum manifest
- `assets/images/`: pre-exported Docker image tarballs
- `assets/models/`: GGUF files, embedding snapshot, and Modelfiles for local model creation
- `scripts/build_images.sh`: builds and tags the exact offline image names expected by the bundle
- `scripts/export_images.sh`: exports the offline-tagged images into tarballs
- `scripts/build_bundle.sh`: assembles the final bootstrap archive

## Prep Checklist

1. Place the required RHEL 9 Docker RPMs in `assets/rhel9-rpms/`.
   - On a connected machine, you can stage them with `bash scripts/fetch_rhel9_docker_rpms.sh`.
2. Build and tag the offline Docker images with `scripts/build_images.sh`.
3. Export the image tarballs with `scripts/export_images.sh`.
4. Place the GGUF files in `assets/models/blobs/`.
5. Stage the local `all-MiniLM-L6-v2` sentence-transformers snapshot into `assets/models/embeddings/all-MiniLM-L6-v2/`.
6. Review or update the Modelfiles in `assets/models/modelfiles/`.
7. Run `scripts/build_bundle.sh` to create `output/loomin-docs-bootstrap.tar.gz`.

Suggested online preparation flow:

```bash
cd deploy
bash scripts/fetch_rhel9_docker_rpms.sh
bash scripts/build_images.sh
bash scripts/export_images.sh
bash scripts/build_bundle.sh
```

Required image tarballs:

- `assets/images/loomin-docs-frontend_offline.tar`
- `assets/images/loomin-docs-backend_offline.tar`
- `assets/images/ollama_ollama_offline.tar`

Required model assets:

- `assets/models/blobs/Llama-3.1-8B-Instruct-Q3_K_M.gguf`
- `assets/models/blobs/Mistral-7B-Instruct-v0.3-Q4_K_M.gguf`
- `assets/models/embeddings/all-MiniLM-L6-v2/`

Required RPM classes:

- `containerd.io-*.rpm`
- `docker-ce-*.rpm`
- `docker-ce-cli-*.rpm`
- `docker-buildx-plugin-*.rpm`
- `docker-compose-plugin-*.rpm`

## Clean VM Install

1. Copy the bootstrap archive to the target RHEL 9 machine.
2. Extract it.
3. Run `chmod +x setup.sh`.
4. Run `./setup.sh`.
5. Open `http://localhost:5173`.

The bootstrap script now fails fast if:

- required RPMs are missing
- image tarballs are missing
- GGUF or embedding assets are missing
- Docker does not become ready
- Ollama models fail to seed
- backend health or model availability checks fail

## Local Host Alias

The checked-in Modelfiles under `assets/models/modelfiles/` use container paths such as `/models/blobs/...` and are meant for the offline Docker deployment.

If you want to create the same Ollama alias on your local host machine from the staged GGUF, use:

```bash
bash deploy/scripts/create_local_ollama_alias.sh
```

That creates the local `loomin-llama3` alias from the host filesystem path instead of the container mount path.

## Air-Gapped RAG Requirement

The backend is configured to require a local embedding snapshot at runtime inside the deployment stack. If `assets/models/embeddings/all-MiniLM-L6-v2/` is missing, the backend should fail to start rather than silently falling back to a non-portable online download path.
