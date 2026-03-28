export type DocumentRecord = {
  id: number;
  title: string;
  markdown_content: string;
  content_json: Record<string, unknown>;
  latest_update_blob: string;
  created_at: string;
  updated_at: string;
};

export type DocumentVersion = {
  id: number;
  document_id: number;
  markdown_content: string;
  content_json: Record<string, unknown>;
  source: string;
  created_at: string;
};

export type AssetRecord = {
  id: number;
  filename: string;
  media_type: string;
  byte_size: number;
  status: string;
  created_at: string;
};

export type Citation = {
  asset_id: number;
  asset_name: string;
  chunk_id: number;
  page_number?: number | null;
  snippet: string;
  score: number;
};

export type AssistantMetadata = {
  request_id: string;
  retrieval_ms: number;
  generation_tps: number;
  model_key: string;
  document_tokens: number;
  retrieved_tokens: number;
  total_context_tokens: number;
  context_window: number;
  context_utilization: number;
};

export type AssistantResponse = {
  message: string;
  citations: Citation[];
  metadata: AssistantMetadata;
  applied_operation?: {
    type: string;
    instruction: string;
    content: string;
  } | null;
};

export type ModelProfile = {
  key: string;
  display_name: string;
  ollama_model: string;
  aliases?: string[];
  context_window: number;
  completion_reserve: number;
  available?: boolean;
  resolved_model?: string | null;
};

export type ChatMessage = {
  id: string;
  role: 'user' | 'assistant' | 'system';
  content: string;
  citations?: Citation[];
  metadata?: AssistantMetadata;
  state?: 'default' | 'pending' | 'error';
};

export type SyncPayload =
  | {
      type: 'sync';
      update_blob: string;
      client_id: string;
    }
  | {
      type: 'snapshot';
      markdown_content: string;
      content_json: Record<string, unknown>;
      update_blob: string;
      client_id: string;
    };
