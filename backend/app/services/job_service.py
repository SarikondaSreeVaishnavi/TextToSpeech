import hashlib
import uuid
from pathlib import Path
from ..core.config import AUDIO_DIR
from ..database.db import db
from .tts_service import GeminiTextToSpeechProvider
from .gemini_service import GeminiQuotaError

def split_segments(text: str, limit: int = 1800) -> list[str]:
    paragraphs = [part.strip() for part in text.split("\n\n") if part.strip()]
    segments, current = [], ""
    for paragraph in paragraphs:
        if len(current) + len(paragraph) + 2 <= limit:
            current = f"{current}\n\n{paragraph}".strip()
            continue
        if current:
            segments.append(current)
        current = paragraph
        while len(current) > limit:
            split_at = current.rfind(" ", 0, limit)
            split_at = split_at if split_at > 0 else limit
            segments.append(current[:split_at].strip())
            current = current[split_at:].strip()
    if current:
        segments.append(current)
    return segments

async def generate_chapter(chapter_id: str, voice: str = "Kore") -> dict:
    with db() as connection:
        chapter = connection.execute("SELECT * FROM chapters WHERE id = ?", (chapter_id,)).fetchone()
        if not chapter:
            raise ValueError("Chapter not found")
        book = connection.execute("SELECT * FROM books WHERE id = ?", (chapter["book_id"],)).fetchone()
    segments = split_segments(chapter["extracted_text"])
    profile = {}
    if book["narration_profile"]:
        import json
        profile = json.loads(book["narration_profile"])
    style = (
        f"{profile.get('narration_style', 'Clear and natural audiobook storytelling')}. "
        f"{profile.get('mood', 'Natural and engaging')}."
    )
    provider = GeminiTextToSpeechProvider()
    completed = 0
    for index, segment in enumerate(segments, start=1):
        text_hash = hashlib.sha256(segment.encode("utf-8")).hexdigest()
        with db() as connection:
            existing = connection.execute(
                "SELECT * FROM audio_segments WHERE chapter_id=? AND segment_number=?",
                (chapter_id, index),
            ).fetchone()
            if existing and existing["generation_status"] == "completed" and existing["audio_path"]:
                if Path(existing["audio_path"]).is_file():
                    completed += 1
                    continue
            connection.execute(
                """INSERT INTO audio_segments
                   (id, chapter_id, segment_number, text_hash, voice, tts_provider, model_name, generation_status)
                   VALUES (?, ?, ?, ?, ?, 'gemini', ?, 'generating')
                   ON CONFLICT(chapter_id, segment_number) DO UPDATE SET
                   text_hash=excluded.text_hash, voice=excluded.voice,
                   generation_status='generating', error_message=NULL""",
                (existing["id"] if existing else str(uuid.uuid4()), chapter_id, index, text_hash,
                 voice, provider.gemini.tts_model),
            )
        try:
            audio = await provider.synthesize(segment, voice, style)
        except GeminiQuotaError as error:
            with db() as connection:
                connection.execute(
                    "UPDATE audio_segments SET generation_status='paused', error_message=? WHERE chapter_id=? AND segment_number=?",
                    (str(error), chapter_id, index),
                )
                connection.execute(
                    "UPDATE chapters SET generation_status='paused', error_message=? WHERE id=?",
                    (str(error), chapter_id),
                )
                connection.execute("UPDATE books SET processing_status='paused' WHERE id=?", (chapter["book_id"],))
            return {"status": "paused", "message": str(error), "completed_segments": completed}
        except Exception as error:
            with db() as connection:
                connection.execute(
                    "UPDATE audio_segments SET generation_status='failed', error_message=? WHERE chapter_id=? AND segment_number=?",
                    ("Gemini could not generate this audio segment.", chapter_id, index),
                )
                connection.execute(
                    "UPDATE chapters SET generation_status='failed', error_message=? WHERE id=?",
                    ("Gemini could not generate this chapter.", chapter_id),
                )
            raise
        target = AUDIO_DIR / f"{chapter_id}-{index:04d}.wav"
        target.write_bytes(audio)
        with db() as connection:
            connection.execute(
                "UPDATE audio_segments SET audio_path=?, generation_status='completed', error_message=NULL WHERE chapter_id=? AND segment_number=?",
                (str(target), chapter_id, index),
            )
        completed += 1
    with db() as connection:
        connection.execute("UPDATE chapters SET generation_status='completed', error_message=NULL WHERE id=?", (chapter_id,))
        waiting = connection.execute(
            "SELECT 1 FROM chapters WHERE book_id=? AND generation_status NOT IN ('completed') LIMIT 1",
            (chapter["book_id"],),
        ).fetchone()
        connection.execute(
            "UPDATE books SET processing_status=? WHERE id=?",
            ("completed" if not waiting else "processing", chapter["book_id"]),
        )
    return {"status": "completed", "completed_segments": completed}
