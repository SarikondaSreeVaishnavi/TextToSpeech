import re
from pathlib import Path
import fitz
from docx import Document
from ebooklib import epub, ITEM_DOCUMENT
from bs4 import BeautifulSoup
import pytesseract

class DocumentExtractionError(Exception):
    pass

CHAPTER_PATTERN = re.compile(
    r"(?im)^\s*(?:chapter|part)\s+(?:[a-z]+|\d+|[ivxlcdm]+)(?:\b|[:.\s-])",
)

def extract_pdf(path: Path) -> str:
    if not path.read_bytes()[:8].startswith(b"%PDF-"):
        raise DocumentExtractionError("The file is not a valid PDF.")
    pages = []
    try:
        with fitz.open(path) as document:
            for page in document:
                text = page.get_text("text").strip()
                if not text:
                    pixmap = page.get_pixmap(dpi=200)
                    image_path = path.with_suffix(".ocr.png")
                    try:
                        pixmap.save(image_path)
                        text = pytesseract.image_to_string(str(image_path)).strip()
                    except (OSError, pytesseract.TesseractNotFoundError):
                        raise DocumentExtractionError(
                            "This page appears to be scanned and OCR is unavailable on the server."
                        )
                    finally:
                        image_path.unlink(missing_ok=True)
                if text:
                    pages.append(text)
    except (fitz.FileDataError, fitz.EmptyFileError) as error:
        raise DocumentExtractionError("The PDF is corrupted or cannot be opened.") from error
    return "\n\n".join(pages)

def extract_epub(path: Path) -> str:
    book = epub.read_epub(str(path))
    sections = []
    for item in book.get_items():
        if item.get_type() == ITEM_DOCUMENT:
            soup = BeautifulSoup(item.get_content(), "html.parser")
            text = soup.get_text("\n", strip=True)
            if text:
                sections.append(text)
    return "\n\n".join(sections)

def extract_docx(path: Path) -> str:
    document = Document(str(path))
    paragraphs = [p.text.strip() for p in document.paragraphs if p.text.strip()]
    return "\n\n".join(paragraphs)

def extract_text(path: Path) -> str:
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        text = extract_pdf(path)
    elif suffix == ".epub":
        text = extract_epub(path)
    elif suffix == ".docx":
        text = extract_docx(path)
    elif suffix == ".txt":
        text = path.read_text(encoding="utf-8", errors="replace")
    else:
        raise ValueError("Unsupported document type")
    text = re.sub(r"\r\n?", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()

def detect_chapters(text: str) -> list[dict]:
    matches = list(CHAPTER_PATTERN.finditer(text))
    if not matches:
        return [{"title": "Chapter 1", "text": text.strip()}] if text.strip() else []
    chapters = []
    for index, match in enumerate(matches):
        start = match.start()
        while start < match.end() and text[start] in "\r\n":
            start += 1
        end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        newline = text.find("\n", start, end)
        heading_end = newline if newline >= 0 else end
        heading = text[start:heading_end].strip()
        body = text[start:end].strip()
        chapters.append({"title": heading[:200] or f"Chapter {index + 1}", "text": body})
    return chapters
