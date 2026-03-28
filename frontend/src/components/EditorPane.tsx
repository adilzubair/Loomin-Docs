import type { Editor } from '@tiptap/react';

export function EditorPane({
  editor,
  EditorContent,
  selectionText,
  onSelectionAction,
  isSelectionPending,
}: {
  editor: Editor | null;
  EditorContent: typeof import('@tiptap/react').EditorContent;
  selectionText: string;
  onSelectionAction: (instruction: 'summarize' | 'improve') => Promise<void>;
  isSelectionPending: boolean;
}) {
  const selectionWordCount = selectionText.trim().split(/\s+/).filter(Boolean).length;

  return (
    <section className="editor-pane">
      <div className="editor-pane__header">
        <p className="eyebrow">Collaborative editor</p>
        <div className="editor-pane__toolbar">
          <button
            type="button"
            onClick={() => editor?.chain().focus().toggleBold().run()}
            className={editor?.isActive('bold') ? 'is-active' : ''}
          >
            Bold
          </button>
          <button
            type="button"
            onClick={() => editor?.chain().focus().toggleItalic().run()}
            className={editor?.isActive('italic') ? 'is-active' : ''}
          >
            Italic
          </button>
          <button type="button" onClick={() => editor?.chain().focus().toggleBulletList().run()}>
            Bullets
          </button>
          <button type="button" onClick={() => editor?.chain().focus().toggleHeading({ level: 2 }).run()}>
            H2
          </button>
        </div>
      </div>
      <div className="editor-pane__selection">
        <div className="editor-pane__selection-copy">
          <p className="eyebrow">Selection</p>
          <strong>{selectionWordCount > 0 ? `${selectionWordCount} words selected` : 'No selection yet'}</strong>
          <p className="editor-pane__selection-preview">
            {selectionWordCount > 0
              ? selectionText.slice(0, 220)
              : 'Highlight text in the editor to summarize or improve it in place.'}
          </p>
        </div>
        <div className="editor-pane__selection-actions">
          <button
            type="button"
            onClick={() => void onSelectionAction('summarize')}
            disabled={!selectionWordCount || isSelectionPending}
          >
            {isSelectionPending ? 'Working…' : 'Summarize'}
          </button>
          <button
            type="button"
            onClick={() => void onSelectionAction('improve')}
            disabled={!selectionWordCount || isSelectionPending}
          >
            {isSelectionPending ? 'Working…' : 'Improve'}
          </button>
        </div>
      </div>
      <div className="editor-pane__body">
        <EditorContent editor={editor} />
      </div>
    </section>
  );
}
