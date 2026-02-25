"""
fetch_metadata.py

Purpose
- Query iTunes first and auto-accept if confidence >= 0.85
- If confidence < threshold, query Deezer and auto-accept if >= threshold
- Otherwise, list Deezer candidates (max 10) and allow manual selection [0 = none]
- Covers are ALWAYS 3000×3000

Inputs/Outputs
- Input file: titles.txt (lines in the format: filename|Artist|Title)
- Output OK: metadata.txt (matched metadata lines for apply_metadata)
- Output unmatched: unmatched.txt (entries to handle manually)
- Covers dir: covers/ (created if missing)

"""

import time
import random
from pathlib import Path
import requests
from utils import safe_filename, confidence_score

# -------------------------
# Configuration
# -------------------------

BASE_DIR = Path.cwd().resolve()
TITLES_FILE = BASE_DIR / "titles.txt"
METADATA_FILE = BASE_DIR / "metadata.txt"
UNMATCHED_FILE = BASE_DIR / "unmatched.txt"
COVERS_DIR = BASE_DIR / "covers"

# Metadata Fetching Config
USER_AGENT = "MusicTaggerCLI/0.5"
CONFIDENCE_THRESHOLD = 0.85
MAX_RESULTS = 10

# -------------------------
# HTTP session
# -------------------------

session = requests.Session()
session.headers.update({"User-Agent": USER_AGENT})

# -------------------------
# iTunes
# -------------------------


def itunes_search(artist: str, title: str):
    """Search the iTunes API for a song.

    Args:
        artist: Artist name to include in the query.
        title: Track title to include in the query.

    Returns:
        A list of result dictionaries from iTunes Search API.

    Raises:
        requests.HTTPError: If the HTTP request fails.
    """
    url = "https://itunes.apple.com/search"
    params = {
        "term": f"{artist} {title}",
        "media": "music",
        "entity": "song",
        "limit": MAX_RESULTS,
    }
    r = session.get(url, params=params, timeout=15)
    r.raise_for_status()
    return r.json().get("results", [])


def itunes_metadata(item):
    """Map a raw iTunes search item to a normalized metadata dict.

    Args:
        item: A single result object from iTunes Search API.

    Returns:
        Dict with keys: title, artist, album, album_artist, genre, year,
        track, track_total, disc, disc_total, artwork, source.
    """
    return {
        "title": item.get("trackName", ""),
        "artist": item.get("artistName", ""),
        "album": item.get("collectionName", ""),
        "album_artist": item.get("artistName", ""),
        "genre": item.get("primaryGenreName", ""),
        "year": item.get("releaseDate", "")[:4],
        "track": str(item.get("trackNumber", "")),
        "track_total": str(item.get("trackCount", "")),
        "disc": str(item.get("discNumber", "")),
        "disc_total": str(item.get("discCount", "")),
        "artwork": item.get("artworkUrl100", ""),
        "source": "itunes",
    }


# -------------------------
# Deezer
# -------------------------


def deezer_search(title: str):
    """Search the Deezer API for a song by title.

    Args:
        title: Track title to search.

    Returns:
        A list of result dictionaries from Deezer Search API.

    Raises:
        requests.HTTPError: If the HTTP request fails.
    """
    url = "https://api.deezer.com/search"
    params = {"q": title, "limit": MAX_RESULTS}
    r = session.get(url, params=params, timeout=15)
    r.raise_for_status()
    return r.json().get("data", [])


def deezer_metadata(item):
    """Map a raw Deezer search item to a normalized metadata dict.

    Args:
        item: A single result object from Deezer Search API.

    Returns:
        Dict with keys: title, artist, album, album_artist, genre, year,
        track, track_total, disc, disc_total, artwork, source.
    """
    return {
        "title": item.get("title", ""),
        "artist": item.get("artist", {}).get("name", ""),
        "album": item.get("album", {}).get("title", ""),
        "album_artist": item.get("artist", {}).get("name", ""),
        "genre": "",
        "year": "",
        "track": "",
        "track_total": "",
        "disc": "",
        "disc_total": "",
        "artwork": item.get("album", {}).get("cover_xl", ""),
        "source": "deezer",
    }


# -------------------------
# Cover (3000×3000)
# -------------------------


def download_cover(url: str, artist: str, title: str, source: str) -> str:
    """Download and persist a cover image for a track.

    - Ensures iTunes artwork URLs are upscaled to 3000×3000.
    - Creates `covers/` if missing.
    - Skips download if the target file already exists.

    Args:
        url: Artwork URL from the provider (iTunes or Deezer).
        artist: Artist name for generating the filename.
        title: Track title for generating the filename.
        source: Provider identifier ("itunes" or "deezer").

    Returns:
        Absolute (string) path to the downloaded cover file, or "" if no URL.
    """

    if not url:
        return ""

    if source == "itunes":
        url = url.replace("100x100bb.jpg", "3000x3000bb.jpg")

    filename = f"{safe_filename(artist)}_-_{safe_filename(title)}.jpg"
    path = COVERS_DIR / filename

    COVERS_DIR.mkdir(exist_ok=True)

    if path.exists():
        return str(path)

    r = session.get(url, timeout=20)
    r.raise_for_status()
    path.write_bytes(r.content)
    return str(path)


# -------------------------
# MAIN
# -------------------------


def main() -> bool:
    """Process songs from `titles.txt` and produce metadata/covers.

    Flow:
    - Read lines from `titles.txt` (filename|Artist|Title).
    - Search iTunes; if high confidence, accept and write to `metadata.txt`.
    - If low confidence, search Deezer; accept if above threshold.
    - Otherwise, list Deezer options and let the user pick; write unmatched
      entries to `unmatched.txt`.
    - Download 3000×3000 covers to `covers/` when available.

    Side effects:
    - Writes/creates: `metadata.txt`, `unmatched.txt`, `covers/`.
    - Prints progress and summary to stdout.
    """

    lines = [l.strip() for l in open(TITLES_FILE, encoding="utf-8") if l.strip()]

    ok_count = 0
    fail_count = 0
    cover_used = False

    ok_file = None
    fail_file = None

    for i, line in enumerate(lines, 1):
        filename, artist, title = [p.strip() for p in line.split("|")]

        print(f"\n🎧 ({i}/{len(lines)}) {artist} – {title}")

        # ---------- iTunes ----------
        results = itunes_search(artist, title)

        best = None
        best_score = 0.0

        for item in results:
            score = (
                confidence_score(title, item.get("trackName", "")) * 0.7
                + confidence_score(artist, item.get("artistName", "")) * 0.3
            )
            if score > best_score:
                best_score = score
                best = item

        if best and best_score >= CONFIDENCE_THRESHOLD:
            if not ok_file:
                ok_file = open(METADATA_FILE, "w", encoding="utf-8")

            data = itunes_metadata(best)
            cover = download_cover(
                data["artwork"], data["artist"], data["title"], data["source"]
            )
            if cover:
                cover_used = True

            ok_file.write(
                f"{filename}|{data['title']}|{data['artist']}|"
                f"{data['album']}|{data['album_artist']}|"
                f"{data['genre']}|{data['year']}|"
                f"{data['track']}/{data['track_total']}|"
                f"{data['disc']}/{data['disc_total']}|{cover}\n"
            )
            ok_count += 1
            print(f"  🍎 Auto-accepted iTunes ({best_score:.2f})")
            continue

        # ---------- Deezer ----------
        print("  🔍 Low confidence → searching on Deezer...")
        dz_results = deezer_search(title)

        best = None
        best_score = 0.0

        for item in dz_results:
            score = (
                confidence_score(title, item.get("title", "")) * 0.7
                + confidence_score(artist, item.get("artist", {}).get("name", "")) * 0.3
            )
            if score > best_score:
                best_score = score
                best = item

        if best and best_score >= CONFIDENCE_THRESHOLD:
            if not ok_file:
                ok_file = open(METADATA_FILE, "w", encoding="utf-8")

            data = deezer_metadata(best)
            cover = download_cover(
                data["artwork"], data["artist"], data["title"], data["source"]
            )
            if cover:
                cover_used = True

            ok_file.write(
                f"{filename}|{data['title']}|{data['artist']}|"
                f"{data['album']}|{data['album_artist']}|"
                f"{data['genre']}|{data['year']}|"
                f"{data['track']}/{data['track_total']}|"
                f"{data['disc']}/{data['disc_total']}|{cover}\n"
            )
            ok_count += 1
            print(f"  🎵 Auto-accepted Deezer ({best_score:.2f})")
            continue

        for idx, item in enumerate(dz_results, 1):
            print(
                f" [{idx}] {item.get('title')} – "
                f"{item.get('artist', {}).get('name')} "
                f"({item.get('album', {}).get('title')})"
            )

        print(" [0] None / No match")
        choice = input(" 👉 Choose option: ").strip()

        if choice == "0":
            if not fail_file:
                fail_file = open(UNMATCHED_FILE, "w", encoding="utf-8")

            fail_file.write(f"{filename}|||||||||||\n")
            fail_count += 1
            print("  ❌ Marked as unmatched")
            continue

        sel = dz_results[int(choice) - 1]
        data = deezer_metadata(sel)

        if not ok_file:
            ok_file = open(METADATA_FILE, "w", encoding="utf-8")

        cover = download_cover(
            data["artwork"], data["artist"], data["title"], data["source"]
        )
        if cover:
            cover_used = True

        ok_file.write(
            f"{filename}|{data['title']}|{data['artist']}|"
            f"{data['album']}|{data['album_artist']}|"
            f"{data['genre']}|{data['year']}|"
            f"{data['track']}/{data['track_total']}|"
            f"{data['disc']}/{data['disc_total']}|{cover}\n"
        )

        ok_count += 1
        print("  🎵 Deezer selection applied")

        time.sleep(random.uniform(1.5, 3.0))

    if ok_file:
        ok_file.close()
    if fail_file:
        fail_file.close()

    if fail_count > 0:
        print(f"❌ Unreliable:       {fail_count}")
    if cover_used:
        print(f"📁 Covers:           {COVERS_DIR}/")

    print("\n------------------------------------")
    print(f"✅ Matched metadata: {ok_count}")
    return True


if __name__ == "__main__":
    main()
