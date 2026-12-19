import { useEffect, useMemo, useRef, useState } from "react";
import {
  ArrowDownToLine, ArrowLeft, ArrowUpRight, BookOpen, Check, ChevronDown,
  ChevronRight, CircleHelp, Clock3, File, FileText,
  FileUp, Folder, FolderOpen, Library, LoaderCircle,
  PanelLeftClose, Plus, Search, Settings2, Sparkles,
  Trash2, UploadCloud, X, Zap
} from "lucide-react";

const API = "http://127.0.0.1:8000/api";
const ACCEPTED = ".pdf,.docx,.txt,.md,.xlsx,.xlsm,.csv,.pptx,.html,.htm,.json,.xml,.rtf";

async function apiRequest(url, options = {}) {
  const response = await fetch(`${API}${url}`, options);
  if (!response.ok) {
    const body = await response.json().catch(() => ({ detail: response.statusText }));
    throw new Error(body.detail || "Something went wrong. Please try again.");
  }
  return response;
}

function formatDate(value) {
  if (!value) return "Recently added";
  const date = new Date(value);
  return Number.isNaN(date.getTime())
    ? String(value)
    : new Intl.DateTimeFormat(undefined, { month: "short", day: "numeric", year: "numeric" }).format(date);
}

function fileKind(doc) {
  const kind = (doc?.file_type || doc?.name?.split(".").pop() || "file").toString();
  return kind.replace(".", "").toUpperCase();
}

function App() {
  const [docs, setDocs] = useState([]);
  const [active, setActive] = useState(null);
  const [summary, setSummary] = useState("");
  const [mode, setMode] = useState("medium");
  const [busy, setBusy] = useState(false);
  const [busyLabel, setBusyLabel] = useState("");
  const [error, setError] = useState("");
  const [text, setText] = useState("");
  const [tab, setTab] = useState("home");
  const [search, setSearch] = useState("");
  const [dragging, setDragging] = useState(false);
  const [sidebarOpen, setSidebarOpen] = useState(true);
  const [toast, setToast] = useState("");
  const fileInput = useRef(null);

  const filteredDocs = useMemo(() => {
    const query = search.trim().toLowerCase();
    if (!query) return docs;
    return docs.filter((doc) => `${doc.name || ""} ${doc.file_type || ""}`.toLowerCase().includes(query));
  }, [docs, search]);

  async function refresh() {
    try {
      const data = await (await apiRequest("/history")).json();
      setDocs(data.documents || []);
    } catch {
      setError("Couldn't connect to the local backend. Make sure run_backend.bat is running.");
    }
  }

  useEffect(() => { refresh(); }, []);

  function selectDocument(doc) {
    setActive(doc);
    setSummary(doc.summary || "");
    setTab("workspace");
  }

  async function upload(files) {
    if (!files?.length) return;
    setBusy(true);
    setBusyLabel(files.length > 1 ? "Adding documents…" : "Adding document…");
    setError("");
    try {
      const form = new FormData();
      [...files].forEach((file) => form.append("files", file));
      const data = await (await apiRequest("/documents/upload", { method: "POST", body: form })).json();
      const added = data.documents || [];
      setDocs((current) => [...added, ...current]);
      if (added[0]) selectDocument(added[0]);
      setToast(added.length > 1 ? `${added.length} documents added` : "Document added");
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
      setBusyLabel("");
      if (fileInput.current) fileInput.current.value = "";
    }
  }

  async function addText() {
    if (!text.trim()) return;
    setBusy(true);
    setBusyLabel("Adding text…");
    setError("");
    try {
      const data = await (await apiRequest("/documents/text", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text, name: "Pasted text" })
      })).json();
      setDocs((current) => [data, ...current]);
      selectDocument(data);
      setText("");
      setToast("Text added to your library");
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
      setBusyLabel("");
    }
  }

  async function summarize() {
    if (!active || busy) return;
    setBusy(true);
    setBusyLabel("Reading your document…");
    setError("");
    try {
      const data = await (await apiRequest(`/documents/${active.id}/summarize`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ mode })
      })).json();
      setSummary(data.summary || "");
      setDocs((current) => current.map((doc) => doc.id === active.id ? { ...doc, summary: data.summary } : doc));
      setToast("Summary is ready");
      refresh();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
      setBusyLabel("");
    }
  }

  async function exportAs(format) {
    if (!active) return;
    try {
      const response = await apiRequest(`/export/${active.id}?format=${format}`, { method: "POST" });
      const blob = await response.blob();
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = `summaraiz-summary.${format}`;
      anchor.click();
      URL.revokeObjectURL(url);
      setToast(`${format.toUpperCase()} export downloaded`);
    } catch (err) {
      setError(err.message);
    }
  }

  async function removeDocument(id) {
    try {
      await apiRequest(`/documents/${id}`, { method: "DELETE" });
      setDocs((current) => current.filter((doc) => doc.id !== id));
      if (active?.id === id) {
        setActive(null);
        setSummary("");
              }
      setToast("Document removed");
    } catch (err) {
      setError(err.message);
    }
  }

  function openFilePicker() { fileInput.current?.click(); }

  return (
    <div className={`app-shell ${sidebarOpen ? "" : "sidebar-collapsed"}`}>
      <input ref={fileInput} className="visually-hidden" type="file" multiple accept={ACCEPTED}
        onChange={(event) => upload(event.target.files)} />

      <aside className="sidebar">
        <div className="sidebar-top">
          <button className="brand" onClick={() => setTab("home")} aria-label="summarAIz home">
            <span className="brand-mark"><BookOpen size={19} strokeWidth={2.1} /></span>
            <span className="brand-name">summar<span>AI</span>z</span>
          </button>
          <button className="sidebar-toggle icon-button" onClick={() => setSidebarOpen(false)} title="Collapse sidebar">
            <PanelLeftClose size={17} />
          </button>
        </div>

        <button className="new-document-button" onClick={openFilePicker}>
          <Plus size={17} /> New document <span className="shortcut">⌘ O</span>
        </button>

        <div className="nav-group">
          <div className="nav-label">WORKSPACE</div>
          <button className={`nav-item ${tab === "home" ? "active" : ""}`} onClick={() => setTab("home")}>
            <Folder size={17} /> Overview
          </button>
          <button className={`nav-item ${tab === "library" ? "active" : ""}`} onClick={() => setTab("library")}>
            <Library size={17} /> My library <span className="nav-count">{docs.length}</span>
          </button>
          <button className={`nav-item ${tab === "workspace" ? "active" : ""}`} onClick={() => setTab("workspace")}>
            <FileText size={17} /> Document studio
          </button>
        </div>

        <div className="nav-group recent-nav">
          <div className="nav-label">RECENT</div>
          {docs.slice(0, 5).map((doc) => (
            <button key={doc.id} className={`nav-item recent-item ${active?.id === doc.id ? "active" : ""}`}
              onClick={() => selectDocument(doc)} title={doc.name}>
              <File size={15} /><span className="truncate">{doc.name}</span>
            </button>
          ))}
          {docs.length === 0 && <p className="sidebar-empty">Your recent documents will appear here.</p>}
        </div>

        <div className="sidebar-footer">
          <div className="privacy-mark"><span className="privacy-dot" /> Runs on this device</div>
          <div className="sidebar-version">summarAIz · v1.0</div>
        </div>
      </aside>

      <main className="main-area">
        {!sidebarOpen && <button className="reopen-sidebar icon-button" onClick={() => setSidebarOpen(true)}><PanelLeftClose size={17} /></button>}
        <header className="topbar">
          <div className="breadcrumbs"><span>summarAIz</span><ChevronRight size={13} /><strong>{tab === "home" ? "Overview" : tab === "library" ? "My library" : "Document studio"}</strong></div>
          <div className="topbar-actions">
            <div className="local-badge"><span className="privacy-dot" /> Local workspace</div>
            <button className="icon-button" title="Preferences"><Settings2 size={18} /></button>
          </div>
        </header>

        {error && <div className="notice error-notice"><CircleHelp size={17} /><span>{error}</span><button onClick={() => setError("")}><X size={16} /></button></div>}
        {toast && <div className="toast"><Check size={15} />{toast}<button onClick={() => setToast("")}><X size={14} /></button></div>}

        {tab === "home" && (
          <div className="page-content">
            <section className="welcome-row">
              <div>
                <div className="overline">YOUR PERSONAL READING SPACE</div>
                <h1>A little more clarity.</h1>
                <p className="page-subtitle">Bring your documents together. Keep the ideas that matter.</p>
              </div>
              <button className="button button-primary" onClick={openFilePicker}><Plus size={17} /> Add document</button>
            </section>

            <section className="quick-stats">
              <div className="stat-card"><span className="stat-icon"><FilesIcon /></span><div><strong>{docs.length}</strong><small>Documents saved</small></div></div>
              <div className="stat-card"><span className="stat-icon"><Sparkles size={18} /></span><div><strong>{docs.filter((doc) => doc.summary).length}</strong><small>Summaries created</small></div></div>
              <div className="stat-card"><span className="stat-icon"><Clock3 size={18} /></span><div><strong>{docs.length ? "Ready" : "New"}</strong><small>Your workspace</small></div></div>
            </section>

            <section className="home-grid">
              <div className="section-card add-card">
                <div className="section-heading">
                  <div><div className="overline">GET STARTED</div><h2>Bring something to read.</h2><p>Upload a file or paste text. Your documents stay on this device.</p></div>
                  <span className="heading-icon"><FileUp size={20} /></span>
                </div>
                <div className={`dropzone ${dragging ? "dragging" : ""}`}
                  onDragOver={(event) => { event.preventDefault(); setDragging(true); }}
                  onDragLeave={() => setDragging(false)}
                  onDrop={(event) => { event.preventDefault(); setDragging(false); upload(event.dataTransfer.files); }}>
                  <span className="drop-icon"><UploadCloud size={24} /></span>
                  <strong>{busy ? busyLabel : "Drop files here"}</strong>
                  <span>or <button className="text-button" onClick={openFilePicker}>browse your computer</button></span>
                  <small>PDF, Word, PowerPoint, Excel, text and more</small>
                </div>
                <div className="paste-area">
                  <label htmlFor="paste-text">Or paste text</label>
                  <textarea id="paste-text" value={text} onChange={(event) => setText(event.target.value)}
                    placeholder="Paste an article, lecture notes or a passage you'd like to understand…" />
                  <div className="paste-actions"><span>{text.length.toLocaleString()} characters</span><button className="button button-secondary button-small" onClick={addText} disabled={busy || !text.trim()}><Plus size={15} /> Add text</button></div>
                </div>
              </div>

              <div className="section-card recent-card">
                <div className="section-heading compact">
                  <div><div className="overline">PICK UP WHERE YOU LEFT OFF</div><h2>Recent documents</h2></div>
                  <button className="subtle-link" onClick={() => setTab("library")}>See all <ArrowUpRight size={14} /></button>
                </div>
                {docs.length ? <div className="recent-list">{docs.slice(0, 5).map((doc) => <DocumentRow key={doc.id} doc={doc} onClick={() => selectDocument(doc)} />)}</div>
                  : <div className="empty-state"><span className="empty-icon"><FolderOpen size={22} /></span><strong>Nothing here just yet</strong><p>Your uploaded documents will show up here.</p><button className="text-button" onClick={openFilePicker}>Add your first document <ArrowUpRight size={14} /></button></div>}
              </div>
            </section>

            <section className="quiet-note"><span><Zap size={15} /></span><p><strong>Made for focused reading.</strong> A clear, focused space for understanding your documents.</p></section>
          </div>
        )}

        {tab === "library" && (
          <div className="page-content">
            <section className="page-title-row">
              <div><div className="overline">YOUR WORKSPACE</div><h1>My library</h1><p className="page-subtitle">All your documents, together in one place.</p></div>
              <button className="button button-primary" onClick={openFilePicker}><Plus size={17} /> Add document</button>
            </section>
            <div className="library-toolbar">
              <div className="search-field"><Search size={17} /><input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search documents…" /></div>
              <span className="result-count">{filteredDocs.length} {filteredDocs.length === 1 ? "document" : "documents"}</span>
            </div>
            <div className="section-card library-card">
              {filteredDocs.length ? filteredDocs.map((doc) => <DocumentRow key={doc.id} doc={doc} onClick={() => selectDocument(doc)}
                onDelete={() => removeDocument(doc.id)} />)
                : <div className="empty-state"><span className="empty-icon"><Library size={22} /></span><strong>{docs.length ? "No matching documents" : "Your library is empty"}</strong><p>{docs.length ? "Try another search term." : "Add a document to start building your library."}</p></div>}
            </div>
          </div>
        )}

        {tab === "workspace" && (
          <div className="page-content studio-page">
            {!active ? (
              <>
                <section className="page-title-row"><div><div className="overline">DOCUMENT STUDIO</div><h1>Make sense of it.</h1><p className="page-subtitle">Choose a document to create a clear, useful summary.</p></div><button className="button button-primary" onClick={openFilePicker}><Plus size={17} /> Add document</button></section>
                <div className="section-card choose-document"><div className="empty-state"><span className="empty-icon"><BookOpen size={22} /></span><strong>Select a document to begin</strong><p>Choose one from your recent files or add a new document.</p></div>
                  {docs.slice(0, 4).map((doc) => <DocumentRow key={doc.id} doc={doc} onClick={() => selectDocument(doc)} />)}
                </div>
              </>
            ) : (
              <>
                <div className="studio-heading">
                  <div><button className="back-link" onClick={() => setTab("library")}><ArrowLeft size={14} /> My library</button><h1>{active.name}</h1><p className="page-subtitle">{fileKind(active)} document <span className="dot-separator">·</span> Added {formatDate(active.created_at)}</p></div>
                  <button className="icon-button danger-hover" title="Delete document" onClick={() => removeDocument(active.id)}><Trash2 size={17} /></button>
                </div>
                <div className="studio-layout">
                  <section className="section-card summary-card">
                    <div className="studio-card-header"><div><div className="overline">SUMMARY</div><h2>Understand the essentials.</h2></div><span className="heading-icon"><Sparkles size={19} /></span></div>
                    <div className="mode-selector" role="group" aria-label="Summary length">
                      {[["short", "Short", "Quick overview"], ["medium", "Medium", "Key ideas"], ["detailed", "Detailed", "More context"]].map(([value, label, description]) =>
                        <button key={value} className={`mode-option ${mode === value ? "selected" : ""}`} onClick={() => setMode(value)}>
                          <span className="mode-radio" /><span><strong>{label}</strong><small>{description}</small></span>
                        </button>)}
                    </div>
                    <button className="button button-primary generate-button" onClick={summarize} disabled={busy}>
                      {busy ? <LoaderCircle size={17} className="spin" /> : <Sparkles size={16} />}
                      {busy ? (busyLabel || "Working…") : summary ? "Generate again" : "Generate summary"}
                    </button>
                    {summary ? (
                      <div className="summary-result">
                        <div className="result-toolbar"><span className="result-label"><Check size={14} /> SUMMARY READY</span><div className="export-menu">
                          <button className="button button-secondary button-small" onClick={() => navigator.clipboard?.writeText(summary).then(() => setToast("Summary copied"))}><FileText size={14} /> Copy</button>
                          <div className="export-dropdown"><button className="button button-secondary button-small"><ArrowDownToLine size={14} /> Export <ChevronDown size={13} /></button>
                            <div className="export-options">{["pdf", "docx", "md", "txt"].map((format) => <button key={format} onClick={() => exportAs(format)}>{format.toUpperCase()}</button>)}</div>
                          </div>
                        </div></div>
                        <div className="summary-copy">{summary}</div>
                      </div>
                    ) : <div className="summary-placeholder"><span><BookOpen size={20} /></span><strong>Your summary will appear here</strong><p>Choose a length above, then generate a clear overview of this document.</p></div>}
                  </section>


                </div>
              </>
            )}
          </div>
        )}
      </main>
    </div>
  );
}

function FilesIcon() {
  return <FileText size={18} />;
}

function DocumentRow({ doc, onClick, onDelete }) {
  return (
    <div className="document-row">
      <button className="document-main" onClick={onClick}>
        <span className={`file-icon file-${fileKind(doc).toLowerCase()}`}><FileText size={18} /></span>
        <span className="document-info"><strong>{doc.name}</strong><small>{fileKind(doc)} <i /> {formatDate(doc.created_at)}</small></span>
        {doc.summary && <span className="summary-indicator"><Check size={13} /> Summarized</span>}
        <ChevronRight size={16} className="row-chevron" />
      </button>
      {onDelete && <button className="icon-button row-delete" title="Delete document" onClick={onDelete}><Trash2 size={15} /></button>}
    </div>
  );
}

export default App;
