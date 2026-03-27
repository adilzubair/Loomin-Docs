import { useEffect, useMemo, useRef, useState } from 'react';
import { EditorContent, JSONContent, useEditor } from '@tiptap/react';
import StarterKit from '@tiptap/starter-kit';
import Placeholder from '@tiptap/extension-placeholder';
import Link from '@tiptap/extension-link';
import Collaboration from '@tiptap/extension-collaboration';
import * as Y from 'yjs';

import { api } from '../api';
import type { DocumentRecord, SyncPayload } from '../types';
import { documentToMarkdown, fromBase64, markdownSeedDocument, toBase64, uid } from '../utils';

function createSocketUrl(documentId: number): string {
  const url = new URL(api.baseUrl);
  url.protocol = url.protocol === 'https:' ? 'wss:' : 'ws:';
  url.pathname = `/ws/documents/${documentId}`;
  return url.toString();
}

type EditorState = {
  markdown: string;
  json: JSONContent;
  selectionText: string;
  isConnected: boolean;
  peerLabel: string;
};

export function useCollaborativeEditor(documentRecord: DocumentRecord | null) {
  const doc = useMemo(() => new Y.Doc(), [documentRecord?.id]);
  const clientIdRef = useRef(uid('client'));
  const socketRef = useRef<WebSocket | null>(null);
  const lastRemoteRef = useRef(false);
  const debounceRef = useRef<number | null>(null);
  const [state, setState] = useState<EditorState>({
    markdown: '',
    json: {},
    selectionText: '',
    isConnected: false,
    peerLabel: 'Solo session',
  });

  const editor = useEditor(
    {
      immediatelyRender: false,
      extensions: [
        StarterKit.configure({
          history: false,
        }),
        Link.configure({
          openOnClick: false,
        }),
        Placeholder.configure({
          placeholder: 'Write, refine, and collaborate here.',
        }),
        Collaboration.configure({
          document: doc,
          field: 'document',
        }),
      ],
      editorProps: {
        attributes: {
          class: 'editor-surface',
        },
      },
      onSelectionUpdate({ editor: activeEditor }) {
        setState((current) => ({
          ...current,
          selectionText: activeEditor.state.doc.textBetween(
            activeEditor.state.selection.from,
            activeEditor.state.selection.to,
            ' ',
          ),
        }));
      },
      onUpdate({ editor: activeEditor }) {
        if (lastRemoteRef.current) {
          lastRemoteRef.current = false;
          return;
        }
        const json = activeEditor.getJSON();
        const markdown = documentToMarkdown(json);
        setState((current) => ({
          ...current,
          markdown,
          json,
        }));
        queueSnapshot(markdown, json);
      },
    },
    [doc],
  );

  useEffect(() => {
    if (!documentRecord || !editor) {
      return;
    }
    if (Object.keys(documentRecord.content_json ?? {}).length > 0) {
      editor.commands.setContent(documentRecord.content_json as JSONContent, false);
    } else if (documentRecord.markdown_content.trim()) {
      editor.commands.setContent(markdownSeedDocument(documentRecord.markdown_content), false);
    }
    setState((current) => ({
      ...current,
      markdown: documentRecord.markdown_content,
      json: (documentRecord.content_json as JSONContent) ?? {},
    }));
    connectSocket(documentRecord.id, editor);
    return () => {
      if (socketRef.current) {
        socketRef.current.close();
        socketRef.current = null;
      }
      if (debounceRef.current) {
        window.clearTimeout(debounceRef.current);
      }
    };
  }, [documentRecord?.id, editor]);

  useEffect(() => {
    const onUpdate = (update: Uint8Array) => {
      if (lastRemoteRef.current) {
        return;
      }
      sendPayload({
        type: 'sync',
        update_blob: toBase64(update),
        client_id: clientIdRef.current,
      });
    };
    doc.on('update', onUpdate);
    return () => {
      doc.off('update', onUpdate);
    };
  }, [doc]);

  function connectSocket(documentId: number, activeEditor: NonNullable<typeof editor>) {
    const socket = new WebSocket(createSocketUrl(documentId));
    socketRef.current = socket;
    socket.addEventListener('open', () => {
      setState((current) => ({
        ...current,
        isConnected: true,
        peerLabel: 'Connected',
      }));
      const update = Y.encodeStateAsUpdate(doc);
      sendPayload({
        type: 'sync',
        update_blob: toBase64(update),
        client_id: clientIdRef.current,
      });
    });
    socket.addEventListener('close', () => {
      setState((current) => ({
        ...current,
        isConnected: false,
        peerLabel: 'Reconnecting…',
      }));
    });
    socket.addEventListener('message', (event) => {
      const payload = JSON.parse(String(event.data)) as SyncPayload;
      if (payload.client_id === clientIdRef.current) {
        return;
      }
      if (payload.type === 'sync' && payload.update_blob) {
        lastRemoteRef.current = true;
        Y.applyUpdate(doc, fromBase64(payload.update_blob));
        return;
      }
      if (payload.type === 'snapshot') {
        if (payload.update_blob) {
          lastRemoteRef.current = true;
          Y.applyUpdate(doc, fromBase64(payload.update_blob));
        } else if (payload.content_json && Object.keys(payload.content_json).length > 0) {
          lastRemoteRef.current = true;
          activeEditor.commands.setContent(payload.content_json as JSONContent, false);
        }
        setState((current) => ({
          ...current,
          markdown: payload.markdown_content,
          json: payload.content_json as JSONContent,
        }));
      }
    });
  }

  function sendPayload(payload: SyncPayload) {
    if (socketRef.current?.readyState === WebSocket.OPEN) {
      socketRef.current.send(JSON.stringify(payload));
    }
  }

  function queueSnapshot(markdown: string, json: JSONContent) {
    if (!documentRecord) {
      return;
    }
    if (debounceRef.current) {
      window.clearTimeout(debounceRef.current);
    }
    debounceRef.current = window.setTimeout(async () => {
      const update = Y.encodeStateAsUpdate(doc);
      const payload: SyncPayload = {
        type: 'snapshot',
        markdown_content: markdown,
        content_json: json as Record<string, unknown>,
        update_blob: toBase64(update),
        client_id: clientIdRef.current,
      };
      sendPayload(payload);
      await api.saveSnapshot(documentRecord.id, {
        markdown_content: markdown,
        content_json: json as Record<string, unknown>,
        source: 'autosave',
      });
    }, 700);
  }

  function replaceSelection(content: string) {
    if (!editor) {
      return;
    }
    editor.chain().focus().insertContent(content).run();
  }

  function getCurrentState() {
    if (!editor) {
      return {
        markdown: state.markdown,
        json: state.json,
      };
    }
    return {
      markdown: documentToMarkdown(editor.getJSON()),
      json: editor.getJSON(),
    };
  }

  return {
    editor,
    EditorContent,
    markdown: state.markdown,
    json: state.json,
    selectionText: state.selectionText,
    isConnected: state.isConnected,
    peerLabel: state.peerLabel,
    replaceSelection,
    getCurrentState,
  };
}
