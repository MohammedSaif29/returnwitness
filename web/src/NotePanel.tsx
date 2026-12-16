import { useState } from "react";
import type { Note } from "./types";
import { day } from "./words";

interface Props {
  notes: Note[];
  demoNote: Note;
  busy: boolean;
  error: string;
  onAdd: (note: { text: string; author: string; at: string }) => Promise<boolean>;
}

const localTime = () => new Date(Date.now() - new Date().getTimezoneOffset() * 60000).toISOString().slice(0, 16);

export function NotePanel({ notes, demoNote, busy, error, onAdd }: Props) {
  const [text, setText] = useState("");
  const [author, setAuthor] = useState("");
  const [at, setAt] = useState(localTime);
  const [all, setAll] = useState(false);

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    if (await onAdd({ text, author: author || "Staff", at })) {
      setText("");
      setAuthor("");
      setAt(localTime());
    }
  }

  function useDemoNote() {
    setText(demoNote.text);
    setAuthor(demoNote.author);
    setAt(demoNote.at.slice(0, 16));
  }

  return (
    <aside className="notes" aria-labelledby="notes-title">
      <form onSubmit={submit}>
        <h2 id="notes-title">Staff note</h2>
        <label htmlFor="note-text">What happened?</label>
        <textarea id="note-text" required minLength={3} maxLength={1500} rows={6} value={text} disabled={busy}
          placeholder="English, Hindi or both" onChange={(e) => setText(e.target.value)} />
        <div className="pair">
          <div><label htmlFor="note-by">Written by</label>
            <input id="note-by" maxLength={60} value={author} disabled={busy} onChange={(e) => setAuthor(e.target.value)} /></div>
          <div><label htmlFor="note-at">Date</label>
            <input id="note-at" type="datetime-local" required value={at} disabled={busy} onChange={(e) => setAt(e.target.value)} /></div>
        </div>
        {error && <p className="problem" role="alert">{error}</p>}
        <div className="actions">
          <button className="main" disabled={busy || text.trim().length < 3}>{busy ? "Reading the note" : "Add note"}</button>
          {!text && <button type="button" onClick={useDemoNote}>Fill in the demo note</button>}
        </div>
      </form>
      <h2>Earlier notes</h2>
      <ul className="note-list">
        {(all ? notes : notes.slice(0, 3)).map((n) => (
          <li key={n.note_id}><p>{n.text}</p><p className="source">{n.author}, {day(n.at)}</p></li>
        ))}
      </ul>
      {notes.length > 3 && <button className="plain" onClick={() => setAll(!all)}>{all ? "Show fewer notes" : `Show all ${notes.length} notes`}</button>}
    </aside>
  );
}
