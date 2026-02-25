"""
mp4_to_m4a.py

Integrated media processing tool that performs the following steps:
1. Converts MP4 files to M4A using AAC LC 256 kbps (Apple Music safe).
2. Generates a music list from the converted files.
3. Fetches metadata (iTunes/Deezer) for the files.
4. Applies metadata and cover art using AtomicParsley.

Usage:
    mp4_to_m4a
"""

import sys
import subprocess
import shutil
from pathlib import Path
from utils import check_dependencies_for_mp4_to_m4a, has_video_stream, extract_cover
from audio_tools.fetch_metadata import main as fetch_metadata

# ==============================================================================
# CONFIGURATION
# ==============================================================================

BASE_DIR = Path.cwd().resolve()
OUTPUT_DIR = BASE_DIR / "m4a"
TITLES_FILE = BASE_DIR / "titles.txt"
METADATA_FILE = BASE_DIR / "metadata.txt"
UNMATCHED_FILE = BASE_DIR / "unmatched.txt"
COVERS_DIR = BASE_DIR / "covers"

# ==============================================================================
# PHASE 1: CONVERT MP4 -> M4A (APPLE MUSIC SAFE)
# ==============================================================================


def convert_mp4_files() -> bool:
    """
    Convert all MP4 files in the current directory to M4A.

    Audio policy (IMPORTANT):
    - Always re-encode to AAC LC 256 kbps
    - Apple Music safe
    - Prevents Apple from re-transcoding and degrading quality
    """

    print("\n🎬 PHASE 1: Converting MP4 to M4A (Apple Music Safe)")
    print("===================================================\n")

    mp4_files = sorted(Path(".").glob("*.mp4"))
    if not mp4_files:
        print("❌ No .mp4 files found.")
        return False

    OUTPUT_DIR.mkdir(exist_ok=True)

    print(f"🎶 Files found: {len(mp4_files)}\n")

    for input_file in mp4_files:
        output_file = (OUTPUT_DIR / input_file.name).with_suffix(".m4a")

        print("------------------------------------------")
        print(f"🎵 Processing: {input_file}")
        print("   🔊 Audio → AAC LC 256 kbps (Apple Music safe)")

        if has_video_stream(input_file):
            print("   🎬 VIDEO detected → extracting cover art")
            cover = extract_cover(input_file)

            subprocess.run(
                [
                    "ffmpeg",
                    "-loglevel",
                    "error",
                    "-y",
                    "-i",
                    str(input_file),
                    "-i",
                    str(cover),
                    "-map",
                    "0:a:0",
                    "-map",
                    "1:v:0",
                    "-map_metadata",
                    "0",
                    "-vn",
                    "-c:a",
                    "aac",
                    "-b:a",
                    "256k",
                    "-c:v",
                    "mjpeg",
                    "-disposition:v",
                    "attached_pic",
                    "-movflags",
                    "+faststart",
                    str(output_file),
                ],
                check=True,
            )

            cover.unlink(missing_ok=True)
        else:
            print("   🎧 AUDIO-only detected")

            subprocess.run(
                [
                    "ffmpeg",
                    "-loglevel",
                    "error",
                    "-y",
                    "-i",
                    str(input_file),
                    "-map",
                    "0:a:0",
                    "-map_metadata",
                    "0",
                    "-vn",
                    "-c:a",
                    "aac",
                    "-b:a",
                    "256k",
                    "-movflags",
                    "+faststart",
                    str(output_file),
                ],
                check=True,
            )

    print("------------------------------------------")
    print("✅ Conversion complete")
    return True


# ==============================================================================
# PHASE 2: GENERATE MUSIC LIST
# ==============================================================================


def generate_music_list() -> bool:
    """
    Phase 2: Generate 'titles.txt' by parsing filenames of converted .m4a files.
    Expected format: "Artist - Title.m4a".

    Returns:
        bool: True if successful, False if output directory doesn't exist.
    """
    print("\n📝 PHASE 2: Generating music list...")
    print("========================================\n")

    if not OUTPUT_DIR.exists():
        print(f"❌ Directory {OUTPUT_DIR} does not exist.")
        return False

    m4a_files = sorted(OUTPUT_DIR.glob("*.m4a"))

    if not m4a_files:
        print("⚠️ No .m4a files were found to process.")
        return False

    with open(TITLES_FILE, "w", encoding="utf-8") as f:
        for file_path in m4a_files:
            filename = file_path.name
            base = file_path.stem

            # Assume format: Artist - Title
            parts = base.split(" - ", 1)
            if len(parts) == 2:
                artist = parts[0]
                title = parts[1]
            else:
                # Fallback if separator not found
                artist = "Unknown"
                title = base

            f.write(f"{filename}|{artist}|{title}\n")

    print(f"✅ Music list generated: {TITLES_FILE}")
    return True


# ==============================================================================
# PHASE 4: APPLY METADATA
# ==============================================================================


def apply_metadata() -> bool:
    """
    Applies metadata tags and cover art to M4A files using AtomicParsley.

    Reads from the metadata file generated in the previous step, which contains
    information such as title, artist, album, genre, year, track number, and cover path.
    Iterates through each entry and updates the corresponding M4A file in the output directory.

    Returns:
        bool: True if the process completes successfully.
    """

    print("\n🏷️  PHASE 4: Applying Metadata...")
    print("========================================\n")

    if not METADATA_FILE.exists():
        print(f"❌ No se encontró {METADATA_FILE}")
        sys.exit(1)

    lines = [
        l for l in METADATA_FILE.read_text(encoding="utf-8").splitlines() if l.strip()
    ]
    total = len(lines)
    count = 0
    errors = 0

    print("🎧 Aplicando metadata...")
    print("------------------------------------------")

    for line in lines:
        (
            file,
            title,
            artist,
            album,
            album_artist,
            genre,
            year,
            track_info,
            disc_info,
            cover,
        ) = line.split("|")

        count += 1
        file_path = OUTPUT_DIR / file

        if not file_path.exists():
            print(f"❌ [{count}/{total}] No existe: {file_path}")
            errors += 1
            continue

        track_num, track_total = track_info.split("/")
        disc_num, disc_total = disc_info.split("/")

        cmd = [
            "AtomicParsley",
            str(file_path),
            "--title",
            title,
            "--artist",
            artist,
            "--album",
            album,
            "--albumArtist",
            album_artist,
            "--genre",
            genre,
            "--year",
            year,
            "--tracknum",
            f"{track_num}/{track_total}",
            "--disk",
            f"{disc_num}/{disc_total}",
            "--compilation",
            "false",
        ]

        if cover and Path(cover).exists():
            cmd.extend(["--artwork", cover])
            print("🖼️  Portada aplicada")

        cmd.append("--overWrite")

        print(f"🎵 [{count}/{total}] {artist} – {title}")
        subprocess.run(cmd, check=True)
        print("   ✅ OK\n")

    print("------------------------------------------")
    print("✅ Completado")
    print(f"📊 Procesados: {count}")
    if errors > 0:
        print(f"⚠️ Errores: {errors}")
    return True


# ==============================================================================
# PHASE 5: CLEANUP WORKSPACE
# ==============================================================================


def cleanup_workspace():
    """
    Remove temporary and auxiliary files after a successful run.

    This function deletes:
    - covers/ directory
    - titles.txt
    - metadata.txt
    - unmatched.txt

    Leaves only the final 'm4a/' directory.
    """
    print("\n🧹 Cleaning up workspace...")

    paths_to_remove = [
        COVERS_DIR,
        TITLES_FILE,
        METADATA_FILE,
        UNMATCHED_FILE,
    ]

    for path in paths_to_remove:
        try:
            if path.is_dir():
                shutil.rmtree(path)
                print(f"  🗑️  Removed directory: {path.name}")
            elif path.is_file():
                path.unlink()
                print(f"  🗑️  Removed file: {path.name}")
        except (OSError, shutil.Error) as e:
            print(f"  ⚠️  Failed to remove {path}: {e}")

    print("✅ Cleanup complete")


# ==============================================================================
# MAIN ENTRY POINT
# ==============================================================================


def main():
    """
    Main execution flow:
    1. Check dependencies
    2. Convert MP4 → M4A (Apple Music safe)
    3. Generate titles list
    4. Fetch metadata
    5. Apply metadata and artwork
    6. Cleanup temporary files
    """
    check_dependencies_for_mp4_to_m4a()

    if not convert_mp4_files():
        print("❌ Phase 1 failed or no files to process.")
        sys.exit(1)

    if not generate_music_list():
        print("❌ Phase 2 failed.")
        sys.exit(1)

    if not fetch_metadata():
        print("❌ Phase 3 failed.")
        sys.exit(1)

    if not apply_metadata():
        print("❌ Phase 4 failed.")
        sys.exit(1)

    cleanup_workspace()

    print("\n🎉 ALL TASKS COMPLETED SUCCESSFULLY! 🎉")


if __name__ == "__main__":
    main()
