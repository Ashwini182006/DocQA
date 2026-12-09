import React, { useEffect, useRef, useState } from "react";
import { askQuestion, deleteDocument, listDocuments, uploadDocument } from "./api.js";

function Sources({ sources }) {
  const [open, setOpen] = useState(null);
  if (!sources?.length) return null;
  return (
    <div className="sources">
      <div className="sources-title">Sources</div>
      {sources.map((s) => (
        <div key={s.n} className="source">
          <button className="source-head" onClick={() => setOpen(open === s.n ? null : s.n)}>
            <span className="badge">{s.n}</span>
            <span className="source-name">{s.filename}</span>
            <span className="muted">p.{s.page}</span>
            <span className="muted score">{Math.round(s.score * 100)}% match</span>
          </button>
          {open === s.n && <p className="snippet">{s.snippet}…</p>}
        </div>
      ))}
    </div>
  );
}

export default function App() {
  const [docs, setDocs] = useState([]);
  const [selected, setSelected] = useState([]); // empty = search all
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState("");
  const [dragging, setDragging] = useState(false);
  const fileRef = useRef(null);
  const endRef = useRef(null);

  const refresh = () => listDocuments().then(setDocs).catch((e) => setError(e.message));

  useEffect(() => {
    refresh();
  }, []);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, busy]);

  async function handleFiles(files) {
    setError("");
    setUploading(true);
    for (const file of files) {
      try {
        await uploadDocument(file);
      } catch (e) {
        setError(`${file.name}: ${e.message}`);
      }
    }
    setUploading(false);
    refresh();
  }

  async function handleDelete(id) {
    await deleteDocument(id);
    setSelected((s) => s.filter((x) => x !== id));
    refresh();
  }

  function toggle(id) {
    setSelected((s) => (s.includes(id) ? s.filter((x) => x !== id) : [...s, id]));
  }

  async function send(e) {
    e.preventDefault();
    const question = input.trim();
    if (!question || busy) return;
    setError("");
    const history = messages.map((m) => ({ role: m.role, content: m.content }));
    setMessages((m) => [...m, { role: "user", content: question }]);
    setInput("");
    setBusy(true);
    try {
      const res = await askQuestion(question, selected, history);
      setMessages((m) => [...m, { role: "assistant", content: res.answer, sources: res.sources }]);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="app">
      <aside className="sidebar">
        <h1>DocQA</h1>
        <p className="muted">Upload PDFs and ask questions. Answers cite the page they came from.</p>

        <div
          className={`dropzone ${dragging ? "drag" : ""}`}
          onClick={() => fileRef.current.click()}
          onDragOver={(e) => {
            e.preventDefault();
            setDragging(true);
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={(e) => {
            e.preventDefault();
            setDragging(false);
            handleFiles([...e.dataTransfer.files]);
          }}
        >
          {uploading ? "Processing…" : "Drop PDFs here or click to upload"}
          <input
            ref={fileRef}
            type="file"
            accept="application/pdf"
            multiple
            hidden
            onChange={(e) => {
              handleFiles([...e.target.files]);
              e.target.value = "";
            }}
          />
        </div>

        <div className="doc-list">
          {docs.length === 0 && <p className="muted">No documents yet.</p>}
          {docs.map((d) => (
            <div key={d.id} className={`doc ${selected.includes(d.id) ? "selected" : ""}`}>
              <label>
                <input type="checkbox" checked={selected.includes(d.id)} onChange={() => toggle(d.id)} />
                <span className="doc-name" title={d.filename}>
                  {d.filename}
                </span>
              </label>
              <div className="doc-meta">
                <span className="muted">
                  {d.pages} pages · {d.chunks} chunks
                </span>
                <button className="link danger" onClick={() => handleDelete(d.id)}>
                  Delete
                </button>
              </div>
            </div>
          ))}
        </div>
        {docs.length > 0 && (
          <p className="muted small">
            {selected.length ? `Searching ${selected.length} selected document(s)` : "Searching all documents"}
          </p>
        )}
      </aside>

      <main className="chat">
        <div className="messages">
          {messages.length === 0 && (
            <div className="empty">
              <h2>Ask anything about your documents</h2>
              <p className="muted">Upload a PDF on the left, then ask a question below.</p>
            </div>
          )}
          {messages.map((m, i) => (
            <div key={i} className={`msg ${m.role}`}>
              <div className="bubble">
                <p>{m.content}</p>
                {m.role === "assistant" && <Sources sources={m.sources} />}
              </div>
            </div>
          ))}
          {busy && (
            <div className="msg assistant">
              <div className="bubble typing">Searching documents…</div>
            </div>
          )}
          <div ref={endRef} />
        </div>

        {error && <div className="error">{error}</div>}

        <form className="composer" onSubmit={send}>
          <input
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder={docs.length ? "Ask a question about your PDFs…" : "Upload a PDF first"}
            disabled={!docs.length}
          />
          <button type="submit" disabled={busy || !input.trim() || !docs.length}>
            Send
          </button>
        </form>
      </main>
    </div>
  );
}
