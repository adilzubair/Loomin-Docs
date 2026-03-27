# Architecture Diagram

```mermaid
flowchart LR
  User["Analyst / Writer"] --> Frontend["React + TypeScript Workspace"]
  Frontend --> Editor["TipTap Collaborative Editor"]
  Frontend --> Sidebar["AI Sidebar + Files Panel"]
  Editor <--> WS["FastAPI WebSocket Collaboration Hub"]
  Sidebar --> API["FastAPI HTTP API"]
  API --> SQLite["SQLite<br/>documents, versions, chat history"]
  API --> RAG["Chunking + Embedding + FAISS Index"]
  RAG --> Assets["Local PDF / MD / TXT Assets"]
  API --> Sanitizer["PII Sanitizer"]
  API --> Ollama["Local Ollama Runtime"]
  Ollama --> Models["Local GGUF Models"]
  API --> Trace["Latency + Token Metadata"]
  Trace --> Frontend
  Assets --> Deploy["Offline Bootstrap Bundle"]
  Models --> Deploy
  Deploy --> VM["Clean RHEL 9 VM"]
```
