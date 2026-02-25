# media-tools

Personal collection of scripts for media conversion, processing, and automation (audio/video) built primarily around `ffmpeg`.

**Current tool**
- `mp4_to_m4a`: Converts `.mp4` to Apple Music–safe `.m4a`, fetches metadata, and embeds cover art.

**Requirements**
- Python 3.14+
- `ffmpeg` and `ffprobe` available on `PATH`
- `AtomicParsley` available on `PATH`
- Internet access for iTunes/Deezer metadata lookups
- `uv` if you want to use the provided `bin/mp4_to_m4a` wrapper

**Setup**
- Install dependencies with uv:

```bash
uv sync
```

**Usage (recommended: wrapper)**
- Put the wrapper on your `PATH` (e.g., add its directory to your `.zshrc`).
- Update the hardcoded `PROJECT_DIR` inside `bin/mp4_to_m4a` once.
- Run the wrapper from any folder that contains your `.mp4` files.

```bash
mp4_to_m4a
```

Direct module execution also works when running from the folder with your `.mp4` files:

```bash
python -m audio_tools.main mp4_to_m4a
```

**What it does**
- Converts every `.mp4` in the current directory to `.m4a` using AAC LC 256 kbps
- Extracts cover art from video streams and embeds it when present
- Generates `titles.txt` based on `Artist - Title.m4a` filenames
- Looks up metadata via iTunes, then Deezer if needed
- Writes tags and cover art with `AtomicParsley`

**Outputs**
- `m4a/` — converted audio files
- `titles.txt` — filename|Artist|Title list
- `metadata.txt` — matched metadata for tagging
- `unmatched.txt` — items that require manual selection
- `covers/` — downloaded 3000×3000 cover art

**Cleanup behavior**
- `cleanup_workspace()` runs at the end of the workflow.
- It deletes `covers/`, `titles.txt`, `metadata.txt`, and `unmatched.txt`.
- The `m4a/` output directory is kept.
- To keep intermediate files, comment out the `cleanup_workspace()` call in `src/audio_tools/mp4_to_m4a.py`.
