# Loomin-Docs Offline Deployment

## Contents

- `setup.sh`: installs Docker from local RPMs, loads prebuilt images, starts the stack, and seeds Ollama models
- `docker-compose.yml`: runs the frontend, backend, and Ollama services
- `assets/rhel9-rpms/`: local Docker RPMs and checksum manifest
- `assets/images/`: pre-exported Docker image tarballs
- `assets/models/`: GGUF files, embedding snapshot, and Modelfiles for local model creation
- `scripts/build_bundle.sh`: assembles the final bootstrap archive

## Prep Checklist

1. Place the required RHEL 9 Docker RPMs in `assets/rhel9-rpms/`.
2. Place the exported image tarballs in `assets/images/`.
3. Place the GGUF files in `assets/models/blobs/`.
4. Stage the local `all-MiniLM-L6-v2` sentence-transformers snapshot into `assets/models/embeddings/all-MiniLM-L6-v2/`.
5. Review or update the Modelfiles in `assets/models/modelfiles/`.
6. Run `scripts/build_bundle.sh` to create `output/loomin-docs-bootstrap.tar.gz`.

## Clean VM Install

1. Copy the bootstrap archive to the target RHEL 9 machine.
2. Extract it.
3. Run `chmod +x setup.sh`.
4. Run `./setup.sh`.
5. Open `http://localhost:5173`.

## Local Host Alias

The checked-in Modelfiles under `assets/models/modelfiles/` use container paths such as `/models/blobs/...` and are meant for the offline Docker deployment.

If you want to create the same Ollama alias on your local host machine from the staged GGUF, use:

```bash
bash deploy/scripts/create_local_ollama_alias.sh
```

That creates the local `loomin-llama3` alias from the host filesystem path instead of the container mount path.

## Air-Gapped RAG Requirement

The backend is configured to require a local embedding snapshot at runtime inside the deployment stack. If `assets/models/embeddings/all-MiniLM-L6-v2/` is missing, the backend should fail to start rather than silently falling back to a non-portable online download path.
