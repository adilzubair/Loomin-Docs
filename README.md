# Loomin-Docs

Loomin-Docs is an offline-first collaborative writing workspace built for an air-gapped evaluation environment. The repository is organized into three implementation areas:

- `frontend/`: React + TypeScript editor workspace
- `backend/`: FastAPI collaboration, RAG, persistence, and Ollama integration
- `deploy/`: offline bootstrap scripts, Docker assets, and packaging helpers

Heavy deployment artifacts such as RPMs, Docker image tarballs, and model weights are intentionally excluded from git and generated into ignored directories during packaging.
