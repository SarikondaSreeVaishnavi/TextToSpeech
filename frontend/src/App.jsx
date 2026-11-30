import { useEffect, useState } from "react";
import { Link, Route, Routes, useNavigate, useParams } from "react-router-dom";
import { BookOpen, Headphones, Home, Library, Upload, Volume2, Pause, Play, SkipBack, SkipForward, Search, Trash2, ChevronRight } from "lucide-react";
import { request, uploadBook } from "./services/api";
import { API_URL } from "./services/api";

const nav = [
  { to: "/", label: "Home", icon: Home },
  { to: "/library", label: "Library", icon: Library },
  { to: "/upload", label: "Upload", icon: Upload },
];

function Shell({ children }) {
  return (
    <div className="app-shell">
      <aside className="sidebar">
        <Link className="brand" to="/"><span className="brand-mark"><Volume2 /></span><span>EchoShelf</span></Link>
        <nav>{nav.map(({ to, label, icon: Icon }) => <Link className="nav-item" key={to} to={to}><Icon size={18}/>{label}</Link>)}</nav>
        <div className="sidebar-note"><Headphones size={17}/><span>Gemini narration<br/><b>Free-tier aware</b></span></div>
      </aside>
      <main className="main">{children}</main>
    </div>
  );
}

function Landing() {
  const navigate = useNavigate();
  return (
    <Shell>
      <div className="hero">
        <div className="hero-copy">
          <span className="eyebrow">AI-AWARE AUDIOBOOKS</span>
          <h1>Hear every story<br/>in the way it <em>feels.</em></h1>
          <p>Upload a book and EchoShelf understands its genre, atmosphere, and scenes before creating chapter-by-chapter narration.</p>
          <button className="primary" onClick={() => navigate("/upload")}><Upload size={18}/>Upload your book</button>
        </div>
        <div className="hero-art"><div className="orb"/><div className="record"><Volume2/><span>NOW LISTENING</span></div></div>
      </div>
      <section className="feature-grid">
        <article><span>01</span><h3>Genre-aware</h3><p>Delivery adapts to the mood of fantasy, thriller, romance, or academic writing.</p></article>
        <article><span>02</span><h3>Chapter based</h3><p>Generation runs chapter by chapter so progress survives interruptions.</p></article>
        <article><span>03</span><h3>Gemini powered</h3><p>Analysis and narration stay behind the backend using one configured Gemini key.</p></article>
      </section>
    </Shell>
  );
}

function LibraryPage() {
  const [books, setBooks] = useState([]);
  const [query, setQuery] = useState("");
  useEffect(() => { request("/api/books").then(setBooks).catch(() => setBooks([])); }, []);
  const visible = books.filter(book => book.title.toLowerCase().includes(query.toLowerCase()));
  return (
    <Shell>
      <header className="page-header"><div><span className="eyebrow">YOUR COLLECTION</span><h1>Library</h1></div><Link className="primary compact" to="/upload"><Upload size={17}/>Upload</Link></header>
      <div className="search"><Search size={17}/><input value={query} onChange={e => setQuery(e.target.value)} placeholder="Search books"/></div>
      {visible.length === 0 ? <EmptyLibrary/> : <div className="book-grid">{visible.map(book => <BookCard key={book.id} book={book}/>)}</div>}
    </Shell>
  );
}

function EmptyLibrary() {
  return <div className="empty"><BookOpen/><h2>No books yet</h2><p>Upload a PDF, EPUB, TXT, or DOCX to begin.</p><Link className="primary compact" to="/upload">Choose a book</Link></div>;
}

function BookCard({ book }) {
  const progress = Math.round(book.completion_percentage || 0);
  return (
    <Link className="book-card" to={`/books/${book.id}`}>
      <div className="cover"><span>{book.title.slice(0, 1)}</span></div>
      <div className="book-info"><h3>{book.title}</h3><p>{book.author || book.genre || "Analyzing metadata"}</p>
      <div className="progress-row"><span>{progress}%</span><div className="progress"><i style={{ width: `${progress}%` }}/></div></div></div>
    </Link>
  );
}

function UploadPage() {
  const [file, setFile] = useState(null);
  const [progress, setProgress] = useState(0);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const navigate = useNavigate();
  const choose = selected => {
    setError("");
    if (!selected) return;
    const allowed = [".pdf", ".epub", ".txt", ".docx"];
    if (!allowed.some(ext => selected.name.toLowerCase().endsWith(ext))) {
      setError("Unsupported file type. Choose PDF, EPUB, TXT, or DOCX.");
      return;
    }
    setFile(selected);
  };
  const submit = async () => {
    if (!file) return;
    setBusy(true); setError("");
    try {
      const book = await uploadBook(file, setProgress);
      navigate(`/books/${book.id}`);
    } catch (err) { setError(err.message); }
    finally { setBusy(false); }
  };
  return (
    <Shell>
      <header className="page-header"><div><span className="eyebrow">NEW STORY</span><h1>Upload a book</h1></div></header>
      <div className="upload-layout">
        <label className="dropzone" onDragOver={e => e.preventDefault()} onDrop={e => { e.preventDefault(); choose(e.dataTransfer.files[0]); }}>
          <div className="drop-icon"><Upload/></div>
          <h2>{file ? file.name : "Drop your book here"}</h2>
          <p>{file ? `${(file.size / 1048576).toFixed(1)} MB ready to upload` : "or browse PDF, EPUB, TXT, DOCX"}</p>
          <input type="file" accept=".pdf,.epub,.txt,.docx" onChange={e => choose(e.target.files[0])}/>
          {!file && <span className="browse">Browse files</span>}
        </label>
        <aside className="upload-panel">
          <h3>Before you listen</h3>
          <ul><li><b>1</b><span><strong>Text extraction</strong><small>Chapters and paragraphs are preserved</small></span></li><li><b>2</b><span><strong>Gemini analysis</strong><small>Genre, mood, and narration profile</small></span></li><li><b>3</b><span><strong>Chapter audio</strong><small>Generated locally chapter by chapter</small></span></li></ul>
          {progress > 0 && <div className="upload-progress"><i style={{width: `${progress}%`}}/><span>{progress}%</span></div>}
          {error && <div className="error">{error}</div>}
          <button className="primary full" disabled={!file || busy} onClick={submit}>{busy ? "Uploading..." : "Analyze & prepare"}</button>
        </aside>
      </div>
    </Shell>
  );
}

function BookDetails() {
  const { id } = useParams();
  const [book, setBook] = useState(null);
  const [voices, setVoices] = useState([]);
  const [voice, setVoice] = useState("Kore");
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const refresh = () => request(`/api/books/${id}`).then(setBook);
  useEffect(() => { refresh().catch(() => setBook(null)); request("/api/voices").then(data => setVoices(data.voices)).catch(() => setVoices([])); }, [id]);
  const analyze = async () => {
    setBusy(true); setMessage("");
    try {
      const data = await request(`/api/books/${id}/analyze`, { method: "POST" });
      setMessage(data.status === "cached" ? "Using cached Gemini analysis." : "Analysis complete.");
      refresh();
    } catch (err) { setMessage(err.message); }
    finally { setBusy(false); }
  };
  const generate = async (chapterId) => {
    setBusy(true); setMessage("");
    try {
      const data = await request(`/api/chapters/${chapterId}/generate?voice=${encodeURIComponent(voice)}`, { method: "POST" });
      setMessage(data.status === "paused" ? data.message : "Chapter audio complete.");
      refresh();
    } catch (err) { setMessage(err.message); }
    finally { setBusy(false); }
  };
  if (!book) return <Shell><div className="empty"><h2>Loading book...</h2></div></Shell>;
  const profile = book.narration_profile ? JSON.parse(book.narration_profile) : null;
  return (
    <Shell>
      <header className="detail-header">
        <div className="cover large"><span>{book.title.slice(0,1)}</span></div>
        <div className="detail-copy"><span className="eyebrow">AUDIOBOOK DETAILS</span><h1>{book.title}</h1><p>{book.author || "Author not detected"}</p><div className="tags"><span>{book.genre || "Pending analysis"}</span><span>{book.total_chapters} chapters</span><span>{book.mood || "Mood pending"}</span></div></div>
      </header>
      {message && <div className={message.toLowerCase().includes("quota") || message.toLowerCase().includes("paused") ? "notice pause" : "notice"}>{message}</div>}
      <div className="detail-grid">
        <section className="panel"><div className="panel-title"><h2>Narration profile</h2><button className="text-button" onClick={analyze} disabled={busy}>{profile ? "Refresh analysis" : "Analyze with Gemini"}</button></div>
          {profile ? <div className="profile"><div><span>Style</span><b>{profile.narration_style}</b></div><div><span>Voice</span><b>{profile.recommended_voice || "Kore"}</b></div><div><span>Pace</span><b>{profile.recommended_speed}x</b></div></div> : <p className="muted">Run Gemini analysis to detect genre and narration guidance.</p>}
        </section>
        <section className="panel"><h2>Voice</h2><select value={voice} onChange={e => setVoice(e.target.value)}>{voices.map(item => <option key={item.name} value={item.name}>{item.name}</option>)}</select><p className="muted">Fixed, single-narrator Gemini TTS for this chapter.</p></section>
      </div>
      <section className="chapters panel"><div className="panel-title"><h2>Chapters</h2></div>{book.chapters.map(chapter => <div className="chapter-row" key={chapter.id}><span className="chapter-number">{String(chapter.chapter_number).padStart(2,"0")}</span><div><h3>{chapter.chapter_title}</h3><p>{chapter.generation_status}</p></div>{chapter.generation_status === "completed" ? <Link className="icon-button" to={`/listen/${id}/${chapter.id}`}><Play size={18}/></Link> : <button className="icon-button" onClick={() => generate(chapter.id)} disabled={busy}><ChevronRight size={18}/></button>}</div>)}</section>
    </Shell>
  );
}

function ListenPage() {
  const { bookId, chapterId } = useParams();
  const [book, setBook] = useState(null);
  const [segments, setSegments] = useState([]);
  const [index, setIndex] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [position, setPosition] = useState(0);
  const audioRef = useState(null);
  useEffect(() => {
    request(`/api/books/${bookId}`).then(setBook).catch(() => setBook(null));
    request(`/api/chapters/${chapterId}/audio`).then(data => setSegments(data.segments)).catch(() => setSegments([]));
  }, [bookId, chapterId]);
  const audio = segments[index] ? `${API_URL}/api/audio?path=${encodeURIComponent(segments[index].audio_path)}` : null;
  useEffect(() => { if (!segments[index]) return; const element = audioRef.current; if (!element) return; if (playing) element.play().catch(() => setPlaying(false)); else element.pause(); }, [playing, index, segments]);
  const toggle = () => setPlaying(value => !value);
  const chapterIndex = book?.chapters?.findIndex(chapter => chapter.id === chapterId) ?? 0;
  const saveProgress = element => {
    setPosition(element.currentTime);
    request("/api/reading-progress", { method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify({chapter_id: chapterId, playback_position: element.currentTime, completion_percentage: segments.length ? ((index + element.currentTime / (element.duration || 1)) / segments.length) * 100 : 0}) }).catch(() => {});
  };
  const ended = () => {
    if (index < segments.length - 1) setIndex(value => value + 1);
    else setPlaying(false);
  };
  return (
    <Shell>
      <div className="player-layout">
        <div className="player-cover"><span>{book?.title?.slice(0,1) || "E"}</span></div>
        <div className="now-playing"><span className="eyebrow">NOW PLAYING</span><h1>{book?.chapters?.[chapterIndex]?.chapter_title || "Chapter"}</h1><p>{book?.title}</p>
          <div className="wave">{Array.from({length: 34}).map((_, i) => <i key={i} style={{height: `${12 + (i * 7 % 42)}px`}}/>)}</div>
          {audio && <audio ref={element => audioRef.current = element} src={audio} onEnded={ended} onTimeUpdate={e => saveProgress(e.currentTarget)} />}
          <div className="transport"><button className="icon-button" onClick={() => setIndex(value => Math.max(0, value - 1))} disabled={index === 0}><SkipBack/></button><button className="play-button" onClick={toggle} disabled={!audio}>{playing ? <Pause/> : <Play/>}</button><button className="icon-button" onClick={() => setIndex(value => Math.min(segments.length - 1, value + 1))} disabled={index >= segments.length - 1}><SkipForward/></button></div>
          <small>{Math.floor(position / 60)}:{String(Math.floor(position % 60)).padStart(2,"0")} · Segment {index + 1} of {segments.length}</small>
        </div>
      </div>
    </Shell>
  );
}

function App() {
  return (
    <Routes>
      <Route path="/" element={<Landing/>}/>
      <Route path="/library" element={<LibraryPage/>}/>
      <Route path="/upload" element={<UploadPage/>}/>
      <Route path="/books/:id" element={<BookDetails/>}/>
      <Route path="/listen/:bookId/:chapterId" element={<ListenPage/>}/>
    </Routes>
  );
}

export default App;
