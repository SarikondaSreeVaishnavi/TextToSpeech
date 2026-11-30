# AI-Powered Genre-Aware Audiobook Platform

## Project summary

Build a modern, responsive audiobook platform that converts uploaded PDF, EPUB, DOCX,
and other supported documents into immersive chapter-by-chapter narration. The
application must use AI to identify genre, mood, atmosphere, scenes, and narration
guidance; it must not behave as a basic PDF-to-text-to-speech converter.

## Non-negotiable requirements

1. Use Google Gemini exclusively for AI book analysis and Gemini text-to-speech.
2. Do not implement fallback implementations or add alternate narration engines.
3. Do not integrate ElevenLabs or any other paid or alternative TTS provider.
4. Do not enable paid billing or upgrade the account automatically.
5. Keep the project within free-tier usage and avoid unnecessary API calls.
6. Generate narration chapter by chapter rather than for an entire book in one call.
7. Preserve all successfully generated chapter audio on local storage.
8. Continue using `GEMINI_API_KEY` from the project `.env` file. Never expose,
   log, hardcode, or copy the key into source code or the frontend.
9. If the key is absent, add `GEMINI_API_KEY=...` to `.env`; do not request that
   the user paste the key into chat.
10. All Gemini requests must originate from the backend.
11. Model identifiers must be configurable and must not be assumed to exist or to
    have free-tier access.

## Gemini integration

- Load environment configuration with `python-dotenv`.
- Use separate configurable settings for:
  - `GEMINI_API_KEY`
  - `GEMINI_ANALYSIS_MODEL`
  - `GEMINI_TTS_MODEL`
- Validate configuration at startup without logging secret values.
- Before sending requests, use only a chapter-sized payload.
- Cache analysis and audio results so repeated requests do not consume the quota.
- On Gemini free-tier quota or rate-limit errors, pause generation for the affected
  book or job.
- Preserve completed chapters and generated audio without overwriting or deleting
  any prior output.
- Return a safe, informative backend message that does not expose the key or
  provider implementation details beyond the quota/rate-limit state.
- Allow the user to resume later with a resume action. Resume must not regenerate
  chapters that already have successful audio.
- Do not silently switch providers or start paid usage.

## Modular TTS boundary

Keep TTS behind a provider interface or adapter abstraction. The first and only
implementation may be Gemini TTS. The interface must support future providers
without changing upload, chapter, playback, or job-resume code.

Example responsibility split:

- `TextToSpeechProvider`: provider-independent synthesis interface.
- `GeminiTextToSpeechProvider`: Gemini implementation.
- TTS service: provider selection, chapter persistence, quota handling, and resume.

Do not implement or register any alternative provider in the current release.

## Application behavior

- Accept PDF and supported document uploads.
- Extract text while preserving useful chapter boundaries.
- Analyze the book's genre, mood, atmosphere, scenes, and narration requirements.
- Use Gemini analysis guidance to create chapter and scene narration.
- Synthesize chapters independently and persist progress after each successful
  chapter.
- Display clear states for analyzing, synthesizing, paused, failed, completed,
  and resume-ready jobs.
- Show an informative quota/rate-limit pause message that includes the next
  supported user action.
- Continue to allow playback of previously generated audio while synthesis is
  paused.

## Technology stack

### Frontend

- React
- Vite
- Tailwind CSS
- React Router
- Lucide React icons
- HTML5 Audio API

### Backend

- Python
- FastAPI
- Uvicorn
- Pydantic
- python-dotenv
- PyMuPDF
- EbookLib
- python-docx
- SQLite

### Storage

- SQLite for preferences, metadata, chapter state, and reading progress.
- Local filesystem for uploads and generated audio.
- Storage and TTS abstractions so deployment targets can change later.

## User interface

- Modern dark-theme experience.
- Deep navy, charcoal, and subtle purple tones.
- Clean typography and restrained gradients.
- Polished chapter and audiobook navigation.
- Responsive desktop, tablet, and mobile layouts.
- An audio player that remains usable when generation is paused.
- Informative error and quota states without noisy or excessive animations.

## Secret and generated-file protection

- The project root must contain a comprehensive `.gitignore`.
- `.env` and other local environment files must be ignored.
- `.env.example` may contain variable names and clearly marked placeholder values,
  never a real key.
- Generated audio, uploads, databases, caches, temporary files, virtual
  environments, dependencies, and model artifacts must be ignored.
- If `.env` was already tracked, remove it from tracking and rotate the key if it
  has been exposed in Git history.
- Before any first push, inspect `git status` and verify that no secret or private
  upload is staged.
