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
          <span className="editor-pane__toolbar-divider" />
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
