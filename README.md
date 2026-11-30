# EchoShelf

EchoShelf is a local-first, genre-aware audiobook application. It extracts PDF,
EPUB, TXT, and DOCX content, analyzes representative passages with Google Gemini,
and generates chapter audio through Gemini text-to-speech.

## Features

- Chapter-aware document extraction
- Gemini book and scene narration analysis
- Gemini single-speaker text-to-speech
- Persistent chapter and segment generation status
- Pause and resume after free-tier quota or rate limits
- Local playback of completed audio
- Reading progress persistence
- Responsive React interface

## Requirements

- Windows 11
- Python 3.14 or a compatible supported Python 3 release
- Node.js 20 or newer
- Gemini API key in the project `.env`

## Configuration

Copy `.env.example` to `.env` if needed, and keep the existing key:

```env
GEMINI_API_KEY=your_existing_key
GEMINI_ANALYSIS_MODEL=gemini-3.8-flash
GEMINI_TTS_MODEL=gemini-3.8-flash-tts
MAX_UPLOAD_BYTES=52428800
```

Model names and availability are account-dependent. The application does not enable
billing or upgrade an account. It does not print or return the API key.

## Run locally

### Terminal 1: backend

```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

### Terminal 2: frontend

```powershell
cd frontend
npm install
npm run dev -- --host 127.0.0.1
```

Open `http://127.0.0.1:5173`.

## API

- `GET /api/health`
- `POST /api/books/upload`
- `GET /api/books`
- `GET /api/books/{book_id}`
- `POST /api/books/{book_id}/analyze`
- `GET /api/books/{book_id}/chapters`
- `POST /api/chapters/{chapter_id}/generate`
- `GET /api/chapters/{chapter_id}/audio`
- `GET /api/voices`
- `POST /api/reading-progress`
- `GET /api/reading-progress/{book_id}`

## Generation behavior

Only Gemini is implemented for analysis and speech generation. When quota or rate
limits are reached, generation marks the affected chapter and book as paused.
Successfully generated segments remain on disk and can still be played. Resume
generation later; completed segments are skipped.

The TTS service uses a provider interface so another provider could be added later,
but no alternative provider is implemented or registered.

## Security

- Keep `.env` private.
- Do not commit uploaded documents or `data/audio`.
- Upload only documents you are authorized to process.
- Gemini requests occur only from the backend.
- Do not enable billing or paid service upgrades through this application.
