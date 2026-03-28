# Offline Model Assets

Populate this directory with both Ollama generation models and the sentence-transformers embedding snapshot before building the bootstrap archive.

Recommended layout:

- `deploy/assets/models/blobs/Llama-3.1-8B-Instruct-Q3_K_M.gguf`
- `deploy/assets/models/blobs/mistral-7b-instruct-v0.3-q4_k_m.gguf`
- `deploy/assets/models/embeddings/all-MiniLM-L6-v2/config.json`
- `deploy/assets/models/embeddings/all-MiniLM-L6-v2/modules.json`
- `deploy/assets/models/embeddings/all-MiniLM-L6-v2/1_Pooling/config.json`
- `deploy/assets/models/modelfiles/loomin-llama3.Modelfile`
- `deploy/assets/models/modelfiles/loomin-mistral.Modelfile`

The `setup.sh` script mounts this directory into both the Ollama and backend containers. Ollama uses the GGUF files and Modelfiles, while the backend loads the local sentence-transformers snapshot directly from `/models/embeddings/all-MiniLM-L6-v2`.

To stage the embedding model on a connected machine, copy the full local snapshot directory for `sentence-transformers/all-MiniLM-L6-v2` into:

- `deploy/assets/models/embeddings/all-MiniLM-L6-v2`
