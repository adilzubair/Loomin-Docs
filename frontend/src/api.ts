import type {
  AssistantResponse,
  AssetRecord,
  DocumentRecord,
  DocumentVersion,
  ModelProfile,
} from './types';
import { createUpdateBlobFromContent, markdownSeedDocument } from './utils';

const API_BASE = import.meta.env.VITE_API_BASE_URL ?? 'http://localhost:8000';

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, init);
  if (!response.ok) {
    const detail = await response.text();
    throw new Error(detail || `Request failed: ${response.status}`);
  }
  return response.json() as Promise<T>;
}

export const api = {
  baseUrl: API_BASE,
  createDocument(title: string): Promise<DocumentRecord> {
    const initialMarkdown = '# Untitled document\n\nStart writing here.';
    const initialJson = markdownSeedDocument(initialMarkdown);
    return request<DocumentRecord>('/api/documents', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        title,
        initial_markdown: initialMarkdown,
        initial_json: initialJson,
        initial_update_blob: createUpdateBlobFromContent(initialJson),
      }),
    });
  },
  getDocument(documentId: number): Promise<DocumentRecord> {
    return request<DocumentRecord>(`/api/documents/${documentId}`);
  },
  saveSnapshot(documentId: number, payload: { title?: string; markdown_content: string; content_json: Record<string, unknown>; latest_update_blob?: string; source: 'autosave' | 'manual' | 'assistant'; }) {
    return request<DocumentRecord>(`/api/documents/${documentId}/snapshot`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
  },
  getVersions(documentId: number): Promise<DocumentVersion[]> {
    return request<DocumentVersion[]>(`/api/documents/${documentId}/versions`);
  },
  getModels(): Promise<ModelProfile[]> {
    return request<ModelProfile[]>('/api/models');
  },
  getAssets(): Promise<AssetRecord[]> {
    return request<AssetRecord[]>('/api/assets');
  },
  async uploadAsset(file: File): Promise<AssetRecord> {
    const formData = new FormData();
    formData.append('file', file);
    return request<AssetRecord>('/api/assets/upload', {
      method: 'POST',
      body: formData,
    });
  },
  reindexAsset(assetId: number): Promise<AssetRecord> {
    return request<AssetRecord>(`/api/assets/${assetId}/reindex`, {
      method: 'POST',
    });
  },
  deleteAsset(assetId: number): Promise<{ status: string }> {
    return request<{ status: string }>(`/api/assets/${assetId}`, { method: 'DELETE' });
  },
  chat(payload: { document_id: number; message: string; model_key: string; selected_text?: string }) {
    return request<AssistantResponse>('/api/assistant/chat', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
  },
  selectionAction(payload: { document_id: number; instruction: 'summarize'; selected_text: string; model_key: string }) {
    return request<AssistantResponse>('/api/assistant/selection-action', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
  },
};
