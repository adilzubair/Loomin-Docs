import { FormEvent, useEffect, useMemo, useRef, useState } from 'react';

import type {
  AssetRecord,
  AssistantMetadata,
  ChatMessage,
  Citation,
  ModelProfile,
} from '../types';
import { bytesLabel } from '../utils';

type SidebarProps = {
  activeTab: 'chat' | 'files';
  onTabChange: (value: 'chat' | 'files') => void;
  messages: ChatMessage[];
  onSend: (message: string) => Promise<void>;
  onSelectionAction: (instruction: 'summarize' | 'improve') => Promise<void>;
  selectionText: string;
  assets: AssetRecord[];
  onUpload: (fileList: FileList | null) => Promise<void>;
  onDeleteAsset: (assetId: number) => Promise<void>;
  onReindexAsset: (assetId: number) => Promise<void>;
  activeModel: ModelProfile | null;
  onCitationClick: (citation: Citation) => void;
  isChatPending: boolean;
  isSelectionPending: boolean;
};

export function Sidebar(props: SidebarProps) {
  const [input, setInput] = useState('');
  const chatLogRef = useRef<HTMLDivElement | null>(null);
  const selectionWordCount = useMemo(
    () => props.selectionText.trim().split(/\s+/).filter(Boolean).length,
    [props.selectionText],
  );

  useEffect(() => {
    const element = chatLogRef.current;
    if (!element) {
      return;
    }
    element.scrollTo({
      top: element.scrollHeight,
      behavior: 'smooth',
    });
  }, [props.messages]);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    if (!input.trim() || props.isChatPending) {
      return;
    }
    await props.onSend(input.trim());
    setInput('');
  }

  return (
    <aside className="sidebar">
      <div className="sidebar__tabs">
        <button
          type="button"
          className={props.activeTab === 'chat' ? 'is-active' : ''}
          onClick={() => props.onTabChange('chat')}
        >
          Assistant
        </button>
        <button
          type="button"
          className={props.activeTab === 'files' ? 'is-active' : ''}
          onClick={() => props.onTabChange('files')}
        >
          Files
        </button>
      </div>

      {props.activeTab === 'chat' ? (
        <div className="sidebar__panel sidebar__panel--chat">
          <div className="selection-card">
            <div className="selection-card__copy">
              <p className="eyebrow">Selection tools</p>
              <strong>{selectionWordCount > 0 ? `${selectionWordCount} words selected` : 'No selection yet'}</strong>
              <p className="selection-card__preview">
                {selectionWordCount > 0
                  ? props.selectionText.slice(0, 180)
                  : 'Highlight text in the editor to summarize or improve it in place.'}
              </p>
            </div>
            <div className="selection-card__actions">
              <button
                type="button"
                onClick={() => props.onSelectionAction('summarize')}
                disabled={!selectionWordCount || props.isSelectionPending}
              >
                {props.isSelectionPending ? 'Working…' : 'Summarize'}
              </button>
              <button
                type="button"
                onClick={() => props.onSelectionAction('improve')}
                disabled={!selectionWordCount || props.isSelectionPending}
              >
                {props.isSelectionPending ? 'Working…' : 'Improve'}
              </button>
            </div>
          </div>

          <div className="chat-log" ref={chatLogRef}>
            {props.messages.map((message) => (
              <article
                key={message.id}
                className={`chat-bubble chat-bubble--${message.role} ${message.state ? `is-${message.state}` : ''}`}
              >
                <header>
                  <span>{messageLabel(message.role, props.activeModel)}</span>
                  {message.metadata ? <MetadataStrip metadata={message.metadata} /> : null}
                </header>
                <p>{message.content}</p>
                {message.citations?.length ? (
                  <div className="citation-list">
                    {message.citations.map((citation) => (
                      <button key={`${citation.asset_id}-${citation.chunk_id}`} type="button" onClick={() => props.onCitationClick(citation)}>
                        {citation.asset_name}
                        {citation.page_number ? ` · p.${citation.page_number}` : ''}
                      </button>
                    ))}
                  </div>
                ) : null}
              </article>
            ))}
          </div>

          <form className="chat-form" onSubmit={handleSubmit}>
            <textarea
              value={input}
              onChange={(event) => setInput(event.target.value)}
              placeholder="Ask the assistant to reason over the current document and uploaded files."
              disabled={props.isChatPending}
            />
            <div className="chat-form__footer">
              <small>
                {props.activeModel?.available
                  ? `Grounded by ${props.activeModel.resolved_model ?? props.activeModel.display_name}`
                  : 'Install or map the selected model in Ollama first.'}
              </small>
              <button type="submit" disabled={props.isChatPending}>
                {props.isChatPending ? 'Thinking…' : 'Send'}
              </button>
            </div>
          </form>
        </div>
      ) : (
        <div className="sidebar__panel">
          <label className="upload-card">
            <input
              type="file"
              multiple
              accept=".pdf,.md,.txt"
              onChange={(event) => void props.onUpload(event.target.files)}
            />
            <span>Drop local reference files or click to upload.</span>
          </label>

          <div className="file-list">
            {props.assets.map((asset) => (
              <article key={asset.id} className="file-card">
                <div>
                  <strong>{asset.filename}</strong>
                  <p>
                    {bytesLabel(asset.byte_size)} · {asset.status}
                  </p>
                </div>
                <div className="file-card__actions">
                  <button type="button" onClick={() => props.onReindexAsset(asset.id)}>
                    Reindex
                  </button>
                  <button type="button" onClick={() => props.onDeleteAsset(asset.id)}>
                    Remove
                  </button>
                </div>
              </article>
            ))}
          </div>
        </div>
      )}
    </aside>
  );
}

function MetadataStrip({ metadata }: { metadata: AssistantMetadata }) {
  return (
    <small className="metadata-strip">
      {metadata.retrieval_ms} ms retrieval · {metadata.generation_tps} tok/s · {Math.round(metadata.context_utilization * 100)}%
      ctx
    </small>
  );
}

function messageLabel(role: ChatMessage['role'], activeModel: ModelProfile | null) {
  if (role === 'assistant') {
    return activeModel?.display_name ?? 'Assistant';
  }
  if (role === 'system') {
    return 'Workspace';
  }
  return 'You';
}
