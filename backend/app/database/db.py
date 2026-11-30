import sqlite3
from contextlib import contextmanager
from ..core.config import DATABASE_PATH

def connect():
    connection = sqlite3.connect(DATABASE_PATH, check_same_thread=False)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection

@contextmanager
def db():
    connection = connect()
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()

def init_db():
    with db() as connection:
        connection.executescript("""
        CREATE TABLE IF NOT EXISTS books (
            id TEXT PRIMARY KEY,
            title TEXT NOT NULL,
            author TEXT,
            file_path TEXT NOT NULL,
            file_type TEXT NOT NULL,
            genre TEXT,
            secondary_genre TEXT,
            mood TEXT,
            narration_profile TEXT,
            total_chapters INTEGER DEFAULT 0,
            processing_status TEXT DEFAULT 'uploaded',
            creation_time TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS chapters (
            id TEXT PRIMARY KEY,
            book_id TEXT NOT NULL,
            chapter_number INTEGER NOT NULL,
            chapter_title TEXT,
            extracted_text TEXT NOT NULL,
            generation_status TEXT DEFAULT 'waiting',
            error_message TEXT,
            FOREIGN KEY(book_id) REFERENCES books(id) ON DELETE CASCADE,
            UNIQUE(book_id, chapter_number)
        );
        CREATE TABLE IF NOT EXISTS audio_segments (
            id TEXT PRIMARY KEY,
            chapter_id TEXT NOT NULL,
            segment_number INTEGER NOT NULL,
            text_hash TEXT NOT NULL,
            audio_path TEXT,
            voice TEXT,
            tts_provider TEXT DEFAULT 'gemini',
            model_name TEXT,
            generation_status TEXT DEFAULT 'waiting',
            error_message TEXT,
            FOREIGN KEY(chapter_id) REFERENCES chapters(id) ON DELETE CASCADE,
            UNIQUE(chapter_id, segment_number)
        );
        CREATE TABLE IF NOT EXISTS reading_progress (
            book_id TEXT PRIMARY KEY,
            chapter_id TEXT,
            playback_position REAL DEFAULT 0,
            completion_percentage REAL DEFAULT 0,
            last_accessed TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(book_id) REFERENCES books(id) ON DELETE CASCADE
        );
        """)
