import type { Editor } from '@tiptap/react';

export function EditorPane({
  editor,
  EditorContent,
}: {
  editor: Editor | null;
  EditorContent: typeof import('@tiptap/react').EditorContent;
}) {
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
      <div className="editor-pane__body">
        <EditorContent editor={editor} />
      </div>
    </section>
  );
}
