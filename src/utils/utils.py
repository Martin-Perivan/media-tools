"""Utility functions for media processing and file handling."""

import sys
import shutil
import os
import subprocess
import tempfile
import unicodedata
from pathlib import Path
from typing import Optional

COVER_SIZE = 3000


def check_dependencies_for_mp4_to_m4a() -> None:
    """
    Ensure external tooling needed for MP4-to-M4A conversion is available.

    Checks for ffmpeg, ffprobe, and AtomicParsley in PATH. If any are missing,
    prints a failure message and exits with status code 1.
    """
    tools = ["ffmpeg", "ffprobe", "AtomicParsley"]
    missing = [t for t in tools if not shutil.which(t)]

    if missing:
        print(f"❌ Missing tools: {', '.join(missing)}")
        sys.exit(1)


def has_video_stream(file: Path) -> bool:
    """
    Check if the given file contains a video stream using ffprobe.

    Args:
        file: Path to the media file to inspect.

    Returns:
        True if at least one video stream is found, False otherwise.
    """

    cmd = [
        "ffprobe",
        "-v",
        "error",
        "-select_streams",
        "v",
        "-show_entries",
        "stream=index",
        "-of",
        "csv=p=0",
        str(file),
    ]
    out = subprocess.run(cmd, capture_output=True, text=True, check=True)
    return bool(out.stdout.strip())


def extract_cover(input_file: Path) -> Optional[Path]:
    """
    Extract a square cover image in high resolution from the video stream.
    Returns the Path to the temporary file or None if extraction fails.

    Args:
        input_file: Path to the media file to extract the cover from.

    Returns:
        Optional[Path]: Path to the extracted cover image or None if failed.
    """

    # Create a temporary cover image path and close the OS-level descriptor
    fd, cover_str = tempfile.mkstemp(suffix=".jpg", prefix="cover_")
    os.close(fd)
    cover = Path(cover_str)

    # Ensure the temp file does not conflict with ffmpeg output
    cover.unlink(missing_ok=True)

    vf = (
        f"scale={COVER_SIZE}:{COVER_SIZE}:force_original_aspect_ratio=increase,"
        f"crop={COVER_SIZE}:{COVER_SIZE}"
    )

    cmd = [
        "ffmpeg",
        "-loglevel",
        "error",
        "-y",
        "-i",
        str(input_file),
        "-vf",
        vf,
        "-frames:v",
        "1",
        "-q:v",
        "2",
        str(cover),
    ]

    try:
        subprocess.run(cmd, check=True)
        # Check that the file was actually created
        return cover if cover.exists() else None
    except (subprocess.CalledProcessError, FileNotFoundError):
        # Use missing_ok to avoid errors if the file does not exist
        cover.unlink(missing_ok=True)
        return None


def normalize(text: str) -> str:
    """Normalize a string for fuzzy matching.

    - Applies NFKD Unicode normalization and strips combining marks (accents).
    - Lowercases, trims, and collapses internal whitespace to single spaces.

    Args:
        text: Raw input text.

    Returns:
        A normalized, lowercase string suitable for comparisons.
    """

    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if not unicodedata.combining(c))
    return " ".join(text.lower().strip().split())


def confidence_score(a: str, b: str) -> float:
    """Compute a simple word-overlap confidence score between two strings.

    The score is the Jaccard ratio of word sets after normalization:
        score = |A ∩ B| / |A ∪ B|

    Args:
        a: First string to compare.
        b: Second string to compare.

    Returns:
        A float in [0.0, 1.0] indicating similarity; 0.0 if either is empty.
    """
    a_set = set[str](normalize(a).split())
    b_set = set[str](normalize(b).split())
    return len(a_set & b_set) / len(a_set | b_set) if a_set and b_set else 0.0


def safe_filename(text: str) -> str:
    """Create a filesystem-safe slug from text.

    - Normalizes and replaces spaces with underscores.
    - Keeps only alphanumeric characters plus '_' and '-'.

    Args:
        text: Arbitrary input text.

    Returns:
        A safe string suitable for filenames.
    """
    text = normalize(text).replace(" ", "_")
    return "".join(c for c in text if c.isalnum() or c in "_-")
