from app.services.document_service import detect_chapters
from app.services.job_service import split_segments

def test_detect_chapters():
    text = "Chapter One: Beginning\n\nIt was a quiet morning.\n\nChapter Two: Departure\n\nThe journey began."
    chapters = detect_chapters(text)
    assert len(chapters) == 2
    assert "Beginning" in chapters[0]["title"]
    assert "Departure" in chapters[1]["title"]

def test_detect_single_chapter():
    chapters = detect_chapters("A short story with no headings.")
    assert len(chapters) == 1
    assert chapters[0]["text"] == "A short story with no headings."

def test_split_segments():
    text = ("A" * 1000) + "\n\n" + ("B" * 1000)
    segments = split_segments(text, limit=1800)
    assert len(segments) == 2
