# Loomin-Docs

Loomin-Docs is an offline-first collaborative writing workspace built for an air-gapped evaluation environment. It combines a collaborative rich-text editor, a grounded local AI assistant, offline retrieval over uploaded files, and a deployable Docker bundle for a clean RHEL 9 VM.

## Repository Layout

- `frontend/`: React + TypeScript editor workspace
- `backend/`: FastAPI collaboration, RAG, persistence, and Ollama integration
- `deploy/`: offline bootstrap scripts, Docker assets, and packaging helpers

Heavy deployment artifacts such as RPMs, Docker image tarballs, and model weights are intentionally excluded from git and generated into ignored directories during packaging.

## Core Features

- Real-time collaborative editor built around TipTap with websocket sync
- Persistent AI sidebar for grounded chat, selection summarization, and rewrite actions
- File ingestion for `.pdf`, `.md`, and `.txt` assets used as RAG context
- SQLite persistence for documents, versions, chat history, and retrieval events
- Ollama model switching with visible context-window utilization
- PII masking before prompt assembly
- JSON response metadata for request tracing and latency visibility

## Local Development

### Backend

```bash
cd backend
python3 -m unittest tests.test_core
uv run uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

For local development outside Docker, the backend now defaults to `http://127.0.0.1:11434` for Ollama. If you want to point it somewhere else, set `OLLAMA_BASE_URL`.

If you are not using the offline `loomin-*` aliases yet, the backend will also fall back to standard local names. For this repository, the primary shipped model is `Llama-3.1-8B-Instruct-Q3_K_M.gguf`, typically exposed locally as `loomin-llama3:latest` or `llama3.1:latest`. You can force a specific local model with:

```bash
export OLLAMA_MODEL_LLAMA3="loomin-llama3:latest"
export OLLAMA_MODEL_MISTRAL=mistral
```

To run the full FAISS + sentence-transformers stack locally, install the optional RAG dependencies and place a local `all-MiniLM-L6-v2` snapshot on disk, then point the backend at it with `EMBEDDING_MODEL_PATH`. The deployment bundle uses the staged path under [`deploy/assets/models/embeddings/all-MiniLM-L6-v2`](/Users/muhamedadil/github/LoominDocs/deploy/assets/models/embeddings).

### Frontend

```bash
cd frontend
npm install
npm run dev
```

## Offline Deployment

The deployable air-gapped bundle lives under [`deploy/`](/Users/muhamedadil/github/LoominDocs/deploy). See:

- [`deploy/README.md`](/Users/muhamedadil/github/LoominDocs/deploy/README.md) for bootstrap instructions
- [`deploy/ARCHITECTURE.md`](/Users/muhamedadil/github/LoominDocs/deploy/ARCHITECTURE.md) for the system diagram
- [`backend/scripts/verify_faithfulness.py`](/Users/muhamedadil/github/LoominDocs/backend/scripts/verify_faithfulness.py) for the deterministic RAG faithfulness check

Recommended packaging sequence on the connected machine:

```bash
cd deploy
bash scripts/fetch_rhel9_docker_rpms.sh
bash scripts/build_images.sh
bash scripts/export_images.sh
bash scripts/build_bundle.sh
```

Before the final archive is built, the offline bundle must include:

- Docker RPMs in [`deploy/assets/rhel9-rpms`](/Users/muhamedadil/github/LoominDocs/deploy/assets/rhel9-rpms)
- exported image tarballs in [`deploy/assets/images`](/Users/muhamedadil/github/LoominDocs/deploy/assets/images)
- GGUF files in [`deploy/assets/models/blobs`](/Users/muhamedadil/github/LoominDocs/deploy/assets/models/blobs)
- embedding snapshot in [`deploy/assets/models/embeddings/all-MiniLM-L6-v2`](/Users/muhamedadil/github/LoominDocs/deploy/assets/models/embeddings/all-MiniLM-L6-v2)

The bootstrap flow is designed to fail fast on missing assets rather than partially start in a broken state.
