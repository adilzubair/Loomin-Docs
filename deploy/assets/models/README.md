# Offline Ollama Models

Populate this directory with local GGUF model files and Ollama Modelfiles before building the bootstrap archive.

Recommended layout:

- `deploy/assets/models/blobs/llama3-8b-instruct-q4_k_m.gguf`
- `deploy/assets/models/blobs/mistral-7b-instruct-v0.3-q4_k_m.gguf`
- `deploy/assets/models/modelfiles/loomin-llama3.Modelfile`
- `deploy/assets/models/modelfiles/loomin-mistral.Modelfile`

The `setup.sh` script mounts this directory into the Ollama container and creates the local models from the provided Modelfiles.
