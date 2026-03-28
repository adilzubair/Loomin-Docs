# Embedding Snapshot

Place the full local sentence-transformers snapshot for `all-MiniLM-L6-v2` in this directory.

Expected final path:

- `deploy/assets/models/embeddings/all-MiniLM-L6-v2/config.json`
- `deploy/assets/models/embeddings/all-MiniLM-L6-v2/modules.json`
- `deploy/assets/models/embeddings/all-MiniLM-L6-v2/1_Pooling/config.json`

The backend loads this snapshot directly from the filesystem and does not download anything at runtime when `REQUIRE_LOCAL_EMBEDDINGS=true`.
