import type { JSONContent } from '@tiptap/react';
import { getSchema } from '@tiptap/core';
import Link from '@tiptap/extension-link';
import StarterKit from '@tiptap/starter-kit';
import { prosemirrorJSONToYDoc } from 'y-prosemirror';
import * as Y from 'yjs';

const editorSchema = getSchema([
  StarterKit.configure({
    history: false,
  }),
  Link.configure({
    openOnClick: false,
  }),
]);

export function estimateTokens(text: string): number {
  const trimmed = text.trim();
  if (!trimmed) {
    return 0;
  }
  return Math.max(1, Math.ceil(trimmed.split(/\s+/).length * 1.35));
}

export function bytesLabel(bytes: number): string {
  if (bytes < 1024) {
    return `${bytes} B`;
  }
  if (bytes < 1024 * 1024) {
    return `${(bytes / 1024).toFixed(1)} KB`;
  }
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

export function uid(prefix: string): string {
  return `${prefix}-${Math.random().toString(36).slice(2, 10)}`;
}

export function toBase64(bytes: Uint8Array): string {
  let binary = '';
  bytes.forEach((byte) => {
    binary += String.fromCharCode(byte);
  });
  return btoa(binary);
}

export function fromBase64(value: string): Uint8Array {
  const binary = atob(value);
  return Uint8Array.from(binary, (character) => character.charCodeAt(0));
}

export function createUpdateBlobFromContent(content: JSONContent): string {
  const ydoc = prosemirrorJSONToYDoc(editorSchema, content, 'document');
  return toBase64(Y.encodeStateAsUpdate(ydoc));
}

export function markdownSeedDocument(markdown: string): JSONContent {
  const lines = markdown.split('\n').filter((line) => line.trim().length > 0);
  return {
    type: 'doc',
    content: lines.map((line) => {
      if (line.startsWith('# ')) {
        return {
          type: 'heading',
          attrs: { level: 1 },
          content: [{ type: 'text', text: line.replace(/^# /, '') }],
        };
      }
      return {
        type: 'paragraph',
        content: [{ type: 'text', text: line }],
      };
    }),
  };
}

export function documentToMarkdown(content: JSONContent | null | undefined): string {
  if (!content) {
    return '';
  }
  return serializeNode(content).trim();
}

function serializeNode(node: JSONContent): string {
  const text = serializeChildren(node.content);
  switch (node.type) {
    case 'doc':
      return serializeChildren(node.content);
    case 'heading':
      return `${'#'.repeat(Number(node.attrs?.level ?? 1))} ${text}\n\n`;
    case 'paragraph':
      return `${text}\n\n`;
    case 'bulletList':
      return (node.content ?? [])
        .map((item) => `- ${serializeChildren(item.content).trim()}`)
        .join('\n')
        .concat('\n\n');
    case 'orderedList':
      return (node.content ?? [])
        .map((item, index) => `${index + 1}. ${serializeChildren(item.content).trim()}`)
        .join('\n')
        .concat('\n\n');
    case 'listItem':
      return serializeChildren(node.content);
    case 'blockquote':
      return `> ${text}\n\n`;
    case 'hardBreak':
      return '\n';
    case 'text':
      return applyMarks(node.text ?? '', node.marks);
    default:
      return text;
  }
}

function serializeChildren(content: JSONContent[] | undefined): string {
  return (content ?? []).map((child) => serializeNode(child)).join('');
}

function applyMarks(text: string, marks: JSONContent['marks']): string {
  let value = text;
  for (const mark of marks ?? []) {
    if (mark.type === 'bold') {
      value = `**${value}**`;
    } else if (mark.type === 'italic') {
      value = `*${value}*`;
    } else if (mark.type === 'link') {
      value = `[${value}](${String(mark.attrs?.href ?? '#')})`;
    }
  }
  return value;
}
