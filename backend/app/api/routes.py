import json
import logging
import shutil
import uuid
from pathlib import Path
from fastapi import APIRouter, UploadFile, File, HTTPException, BackgroundTasks
from fastapi.responses import FileResponse
from pydantic import BaseModel
from ..core.config import UPLOAD_DIR, AUDIO_DIR, MAX_UPLOAD_BYTES
from ..database.db import db
from ..services.document_service import extract_text, detect_chapters
from ..services.gemini_service import GeminiService, GeminiUnavailableError, GeminiQuotaError
from ..services.job_service import generate_chapter

router = APIRouter(prefix="/api")
ALLOWED = {".pdf": "pdf", ".epub": "epub", ".txt": "txt", ".docx": "docx"}
logger = logging.getLogger("echoshelf.upload")

class ProgressInput(BaseModel):
    chapter_id: str | None = None
    playback_position: float = 0
    completion_percentage: float = 0

@router.get("/health")
def health():
    return {"status": "ok", "provider": "gemini", "paid_billing": False}

@router.post("/books/upload")
async def upload_book(file: UploadFile = File(...), background_tasks: BackgroundTasks = None):
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in ALLOWED:
        raise HTTPException(400, "Unsupported file type. Use PDF, EPUB, TXT, or DOCX.")
    content_type = file.content_type or ""
    if content_type.startswith("image/"):
        raise HTTPException(400, "This file must be a document, not an image.")
    book_id = str(uuid.uuid4())
    target = UPLOAD_DIR / f"{book_id}{suffix}"
    size = 0
    try:
        with target.open("wb") as destination:
            while chunk := await file.read(1024 * 1024):
                size += len(chunk)
                if size > MAX_UPLOAD_BYTES:
                    destination.close()
                    target.unlink(missing_ok=True)
                    raise HTTPException(400, "The document exceeds the configured upload size limit.")
                destination.write(chunk)
    except HTTPException:
        raise
    except Exception:
        target.unlink(missing_ok=True)
        raise HTTPException(400, "The uploaded file could not be saved.")
    if size == 0:
        target.unlink(missing_ok=True)
        raise HTTPException(400, "The document is empty.")
    try:
        text = extract_text(target)
    except Exception as error:
        logger.exception("Document extraction failed for suffix=%s", suffix)
        target.unlink(missing_ok=True)
        if hasattr(error, "detail"):
            raise
        message = str(error)
        if len(message) > 180:
            message = "The document could not be parsed."
        raise HTTPException(400, message or "The document could not be extracted.")
    if not text.strip():
        target.unlink(missing_ok=True)
        raise HTTPException(400, "No readable text was found in the document.")
    chapters = detect_chapters(text)
    title = Path(file.filename).stem.replace("_", " ").replace("-", " ").strip() or "Untitled book"
    with db() as connection:
        connection.execute(
            "INSERT INTO books (id,title,file_path,file_type,total_chapters,processing_status) VALUES (?,?,?,?,?,?)",
            (book_id, title, str(target), ALLOWED[suffix], len(chapters), "needs_analysis"),
        )
        for number, chapter in enumerate(chapters, start=1):
            connection.execute(
                "INSERT INTO chapters (id,book_id,chapter_number,chapter_title,extracted_text,generation_status) VALUES (?,?,?,?,?,?)",
                (str(uuid.uuid4()), book_id, number, chapter["title"], chapter["text"], "waiting"),
            )
    return {"id": book_id, "title": title, "total_chapters": len(chapters), "processing_status": "needs_analysis"}

@router.get("/books")
def list_books():
    with db() as connection:
        rows = connection.execute("""
            SELECT b.*, p.playback_position, p.completion_percentage, p.last_accessed
            FROM books b LEFT JOIN reading_progress p ON p.book_id=b.id
            ORDER BY b.creation_time DESC
        """).fetchall()
    return [dict(row) for row in rows]

@router.get("/books/{book_id}")
def get_book(book_id: str):
    with db() as connection:
        book = connection.execute("SELECT * FROM books WHERE id=?", (book_id,)).fetchone()
        if not book:
            raise HTTPException(404, "Book not found")
        chapters = connection.execute(
            "SELECT id,chapter_number,chapter_title,generation_status,error_message FROM chapters WHERE book_id=? ORDER BY chapter_number",
            (book_id,),
        ).fetchall()
        progress = connection.execute("SELECT * FROM reading_progress WHERE book_id=?", (book_id,)).fetchone()
    result = dict(book)
    result["chapters"] = [dict(row) for row in chapters]
    result["progress"] = dict(progress) if progress else None
    return result

@router.post("/books/{book_id}/analyze")
async def analyze_book(book_id: str):
    with db() as connection:
        book = connection.execute("SELECT * FROM books WHERE id=?", (book_id,)).fetchone()
        if not book:
            raise HTTPException(404, "Book not found")
        if book["narration_profile"]:
            return {"status": "cached", "profile": json.loads(book["narration_profile"])}
        chapters = connection.execute(
            "SELECT extracted_text FROM chapters WHERE book_id=? ORDER BY chapter_number",
            (book_id,),
        ).fetchall()
    passages = "\n\n".join(row["extracted_text"][:4000] for row in chapters[:3])
    try:
        profile = await GeminiService().analyze(book["title"], passages)
    except GeminiQuotaError as error:
        with db() as connection:
            connection.execute("UPDATE books SET processing_status='paused' WHERE id=?", (book_id,))
        raise HTTPException(429, str(error))
    except GeminiUnavailableError as error:
        raise HTTPException(503, str(error))
    with db() as connection:
        connection.execute(
            "UPDATE books SET genre=?,secondary_genre=?,mood=?,narration_profile=?,processing_status='ready' WHERE id=?",
            (profile["genre"], profile["secondary_genre"], profile["mood"], json.dumps(profile), book_id),
        )
    return {"status": "completed", "profile": profile}

@router.delete("/books/{book_id}")
def delete_book(book_id: str):
    with db() as connection:
        book = connection.execute("SELECT file_path FROM books WHERE id=?", (book_id,)).fetchone()
        if not book:
            raise HTTPException(404, "Book not found")
        chapter_rows = connection.execute("SELECT id FROM chapters WHERE book_id=?", (book_id,)).fetchall()
        for chapter in chapter_rows:
            for segment in connection.execute("SELECT audio_path FROM audio_segments WHERE chapter_id=?", (chapter["id"],)).fetchall():
                if segment["audio_path"]:
                    Path(segment["audio_path"]).unlink(missing_ok=True)
        connection.execute("DELETE FROM books WHERE id=?", (book_id,))
    Path(book["file_path"]).unlink(missing_ok=True)
    return {"status": "deleted"}

@router.get("/books/{book_id}/chapters")
def book_chapters(book_id: str):
    with db() as connection:
        rows = connection.execute(
            "SELECT id,chapter_number,chapter_title,generation_status,error_message FROM chapters WHERE book_id=? ORDER BY chapter_number",
            (book_id,),
        ).fetchall()
    return [dict(row) for row in rows]

@router.post("/chapters/{chapter_id}/generate")
async def generate(chapter_id: str, voice: str = "Kore", background_tasks: BackgroundTasks = None):
    with db() as connection:
        chapter = connection.execute("SELECT id,chapter_title,generation_status FROM chapters WHERE id=?", (chapter_id,)).fetchone()
        if not chapter:
            raise HTTPException(404, "Chapter not found")
    if chapter["generation_status"] in ("generating", "completed"):
        return {"status": chapter["generation_status"], "completed_segments": 0}
    return await generate_chapter(chapter_id, voice)

@router.get("/chapters/{chapter_id}/audio")
def chapter_audio(chapter_id: str):
    with db() as connection:
        segments = connection.execute(
            "SELECT audio_path FROM audio_segments WHERE chapter_id=? AND generation_status='completed' ORDER BY segment_number",
            (chapter_id,),
        ).fetchall()
    if not segments:
        raise HTTPException(404, "No generated audio is available yet")
    return {"segments": [dict(row) for row in segments]}

@router.get("/audio")
def get_audio(path: str):
    audio_path = Path(path)
    try:
        audio_path = audio_path.resolve()
        audio_path.relative_to(AUDIO_DIR.resolve())
    except (OSError, ValueError):
        raise HTTPException(404, "Audio not found")
    if not audio_path.is_file():
        raise HTTPException(404, "Audio not found")
    return FileResponse(audio_path, media_type="audio/wav")

@router.post("/reading-progress")
def save_progress(payload: ProgressInput):
    with db() as connection:
        if payload.chapter_id:
            book_row = connection.execute(
                "SELECT book_id FROM chapters WHERE id=?", (payload.chapter_id,)
            ).fetchone()
            if not book_row:
                raise HTTPException(404, "Chapter not found")
            book_id = book_row["book_id"]
        else:
            raise HTTPException(400, "A chapter_id is required")
        connection.execute(
            """INSERT INTO reading_progress
               (book_id,chapter_id,playback_position,completion_percentage,last_accessed)
               VALUES (?,?,?,?,CURRENT_TIMESTAMP)
               ON CONFLICT(book_id) DO UPDATE SET
               chapter_id=excluded.chapter_id,
               playback_position=excluded.playback_position,
               completion_percentage=excluded.completion_percentage,
               last_accessed=CURRENT_TIMESTAMP""",
            (book_id, payload.chapter_id, payload.playback_position, payload.completion_percentage),
        )
    return {"status": "saved"}

@router.get("/reading-progress/{book_id}")
def get_progress(book_id: str):
    with db() as connection:
        row = connection.execute("SELECT * FROM reading_progress WHERE book_id=?", (book_id,)).fetchone()
    if not row:
        return None
    return dict(row)

@router.get("/voices")
def voices():
    return {"voices": [
        {"name": "Kore", "characteristics": [], "description": "Gemini prebuilt voice"},
        {"name": "Puck", "characteristics": [], "description": "Gemini prebuilt voice"},
        {"name": "Charon", "characteristics": [], "description": "Gemini prebuilt voice"},
        {"name": "Fenrir", "characteristics": [], "description": "Gemini prebuilt voice"},
        {"name": "Aoede", "characteristics": [], "description": "Gemini prebuilt voice"},
    ], "note": "Availability may vary by Gemini model and account."}
