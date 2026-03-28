import { useEffect, useState } from 'react';

import { api } from './api';
import { EditorPane } from './components/EditorPane';
import { Sidebar } from './components/Sidebar';
import { TopBar } from './components/TopBar';
import { useCollaborativeEditor } from './hooks/useCollaborativeEditor';
import { useWorkspace } from './hooks/useWorkspace';
import type { AssistantMetadata, ChatMessage, Citation } from './types';
import { estimateTokens, uid } from './utils';

export default function App() {
  const workspace = useWorkspace();
  const [activeTab, setActiveTab] = useState<'chat' | 'files'>('chat');
  const [title, setTitle] = useState('Untitled collaboration brief');
  const [messages, setMessages] = useState<ChatMessage[]>([
    {
      id: uid('msg'),
      role: 'system',
      content: 'Upload supporting files, write in the editor, and ask the assistant to ground responses with citations.',
    },
  ]);
  const [latestMetadata, setLatestMetadata] = useState<AssistantMetadata | null>(null);
  const [focusedCitation, setFocusedCitation] = useState<Citation | null>(null);
  const [isChatPending, setIsChatPending] = useState(false);
  const [isSelectionPending, setIsSelectionPending] = useState(false);
  const collaboration = useCollaborativeEditor(workspace.documentRecord);

  const documentTokens = latestMetadata?.document_tokens ?? estimateTokens(collaboration.markdown);
  const retrievedTokens = latestMetadata?.retrieved_tokens ?? 0;
  const contextWindow = workspace.activeModel?.context_window ?? 8192;
  const contextUtilization = latestMetadata?.context_utilization ?? Math.min((documentTokens + retrievedTokens) / contextWindow, 1);

  useEffect(() => {
    if (workspace.documentRecord?.title) {
      setTitle(workspace.documentRecord.title);
    }
  }, [workspace.documentRecord?.title]);

  async function handleSend(message: string) {
    if (!workspace.documentRecord || isChatPending) {
      return;
    }
    setIsChatPending(true);
    setMessages((current) => [...current, { id: uid('msg'), role: 'user', content: message }]);
    const pendingId = uid('msg');
    setMessages((current) => [
      ...current,
      {
        id: pendingId,
        role: 'assistant',
        content: 'Thinking through the document and retrieved evidence…',
        state: 'pending',
      },
    ]);
    try {
      const response = await api.chat({
        document_id: workspace.documentRecord.id,
        message,
        model_key: workspace.modelKey,
        selected_text: collaboration.selectionText || undefined,
      });
      replaceMessage(pendingId, {
        id: pendingId,
        role: 'assistant',
        content: response.message,
        citations: response.citations,
        metadata: response.metadata,
      });
      setLatestMetadata(response.metadata);
      setFocusedCitation(selectPrimaryCitation(response.citations));
    } catch (error) {
      replaceMessage(pendingId, {
        id: pendingId,
        role: 'system',
        content: toErrorMessage(error),
        state: 'error',
      });
    } finally {
      setIsChatPending(false);
    }
  }

  async function handleSelectionAction() {
    if (!workspace.documentRecord || !collaboration.selectionText.trim() || isSelectionPending) {
      return;
    }
    setIsSelectionPending(true);
    const pendingId = uid('msg');
    setMessages((current) => [
      ...current,
      {
        id: pendingId,
        role: 'assistant',
        content: 'Summarizing the selected passage…',
        state: 'pending',
      },
    ]);
    try {
      const response = await api.selectionAction({
        document_id: workspace.documentRecord.id,
        instruction: 'summarize',
        selected_text: collaboration.selectionText,
        model_key: workspace.modelKey,
      });
      if (response.applied_operation?.content) {
        collaboration.replaceSelection(response.applied_operation.content);
        const currentState = collaboration.getCurrentState();
        await api.saveSnapshot(workspace.documentRecord.id, {
          title,
          markdown_content: currentState.markdown,
          content_json: currentState.json as Record<string, unknown>,
          latest_update_blob: currentState.updateBlob,
          source: 'assistant',
        });
        await workspace.refreshVersions(workspace.documentRecord.id);
      }
      replaceMessage(pendingId, {
        id: pendingId,
        role: 'assistant',
        content: response.message,
        citations: response.citations,
        metadata: response.metadata,
      });
      setLatestMetadata(response.metadata);
      setFocusedCitation(selectPrimaryCitation(response.citations));
    } catch (error) {
      replaceMessage(pendingId, {
        id: pendingId,
        role: 'system',
        content: toErrorMessage(error),
        state: 'error',
      });
    } finally {
      setIsSelectionPending(false);
    }
  }

  function replaceMessage(messageId: string, nextMessage: ChatMessage) {
    setMessages((current) =>
      current.map((message) => (message.id === messageId ? nextMessage : message)),
    );
  }

  async function handleUpload(fileList: FileList | null) {
    if (!fileList?.length) {
      return;
    }
    for (const file of Array.from(fileList)) {
      await api.uploadAsset(file);
    }
    await workspace.refreshAssets();
  }

  async function handleDeleteAsset(assetId: number) {
    await api.deleteAsset(assetId);
    await workspace.refreshAssets();
  }

  async function handleReindexAsset(assetId: number) {
    await api.reindexAsset(assetId);
    await workspace.refreshAssets();
  }

  async function handleTitleChange(value: string) {
    setTitle(value);
    if (!workspace.documentRecord) {
      return;
    }
    await api.saveSnapshot(workspace.documentRecord.id, {
      title: value,
      markdown_content: collaboration.markdown,
      content_json: collaboration.json as Record<string, unknown>,
      latest_update_blob: collaboration.getCurrentState().updateBlob,
      source: 'manual',
    });
    await workspace.refreshVersions(workspace.documentRecord.id);
  }

  async function handleCopyShareLink() {
    const documentId = workspace.documentRecord?.id;
    if (!documentId) {
      return;
    }
    const url = new URL(window.location.href);
    url.searchParams.set('doc', String(documentId));
    await navigator.clipboard.writeText(url.toString());
    setMessages((current) => [
      ...current,
      {
        id: uid('msg'),
        role: 'system',
        content: `Share link copied for document #${documentId}. Open it in another browser window or incognito session to join the same collaborative document.`,
      },
    ]);
  }

  if (workspace.loading || !workspace.documentRecord) {
    return <main className="loading-shell">Preparing Loomin-Docs…</main>;
  }

  return (
    <main className="app-shell">
      <TopBar
        title={title}
        onTitleChange={handleTitleChange}
        documentId={workspace.documentRecord.id}
        models={workspace.models}
        modelKey={workspace.modelKey}
        onModelChange={workspace.setModelKey}
        peerLabel={collaboration.peerLabel}
        isConnected={collaboration.isConnected}
        contextUtilization={contextUtilization}
        documentTokens={documentTokens}
        retrievedTokens={retrievedTokens}
        contextWindow={contextWindow}
        modelAvailable={Boolean(workspace.activeModel?.available)}
        resolvedModel={workspace.activeModel?.resolved_model ?? null}
        onCopyShareLink={handleCopyShareLink}
      />

      <section className="workspace">
        <EditorPane
          editor={collaboration.editor}
          EditorContent={collaboration.EditorContent}
          selectionText={collaboration.selectionText}
          onSelectionAction={handleSelectionAction}
          isSelectionPending={isSelectionPending}
        />

        <Sidebar
          activeTab={activeTab}
          onTabChange={setActiveTab}
          messages={messages}
          onSend={handleSend}
          assets={workspace.assets}
          onUpload={handleUpload}
          onDeleteAsset={handleDeleteAsset}
          onReindexAsset={handleReindexAsset}
          activeModel={workspace.activeModel}
          onCitationClick={setFocusedCitation}
          isChatPending={isChatPending}
        />
      </section>

      <footer className="footer-bar">
        <div className="footer-bar__evidence">
          <span className="eyebrow">Evidence Preview</span>
          <strong>
            {focusedCitation
              ? `${focusedCitation.asset_name}${focusedCitation.page_number ? ` · page ${focusedCitation.page_number}` : ''}`
              : 'No citation selected yet'}
          </strong>
          {focusedCitation ? (
            <div className="evidence-preview">
              <p>{formatEvidenceSnippet(focusedCitation.snippet)}</p>
            </div>
          ) : (
            <p>
              Grounded assistant replies will load their strongest citation here automatically. You can also click any citation chip in the chat to inspect a different source snippet.
            </p>
          )}
        </div>
        <div className="footer-bar__meta">
          <span>{workspace.versions.length} {workspace.versions.length === 1 ? 'version' : 'versions'} saved</span>
          <span>{workspace.assets.length} reference {workspace.assets.length === 1 ? 'file' : 'files'}</span>
        </div>
      </footer>
    </main>
  );
}

function toErrorMessage(error: unknown) {
  if (error instanceof Error && error.message) {
    return error.message.replace(/^Error:\s*/, '');
  }
  return 'The assistant request could not be completed. Check the selected model and backend connection.';
}

function selectPrimaryCitation(citations: Citation[]): Citation | null {
  if (!citations.length) {
    return null;
  }
  return [...citations].sort((left, right) => right.score - left.score)[0] ?? null;
}

function formatEvidenceSnippet(snippet: string) {
  const normalized = snippet
    .replace(/\s+/g, ' ')
    .replace(/\s+([,.;:!?])/g, '$1')
    .trim();

  if (normalized.length <= 340) {
    return normalized;
  }

  return `${normalized.slice(0, 337).trimEnd()}...`;
}
