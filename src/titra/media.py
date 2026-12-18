# ----------------------------------------------------------------------------
# src/titra/media.py
# ----------------------------------------------------------------------------

"""ffprobe/ffmpeg helpers. stdin is always /dev/null as an ffmpeg reading stdin can swallow piped filenames."""

import subprocess
import tempfile
from pathlib import Path

VIDEO_EXTS = {".mkv", ".mp4", ".avi", ".webm", ".m4v"}
TEXT_SUB_CODECS = {"subrip", "ass", "ssa", "webvtt", "mov_text"}


def _run(cmd: list[str]) -> tuple[int, str]:
    proc = subprocess.run(cmd, capture_output=True, text=True,
                          stdin=subprocess.DEVNULL)
    return proc.returncode, proc.stderr.strip()


def pick_subtitle_stream(video: Path, language: str = "eng") \
        -> tuple[int, str] | None:
    """Return (absolute_stream_index, kind) for the best subtitle stream,
    or None. kind is 'text', 'bitmap' or 'first'."""
    cmd = ["ffprobe", "-v", "error", "-select_streams", "s",
           "-show_entries", "stream=index,codec_name:stream_tags=language",
           "-of", "csv=p=0", str(video)]
    info, attempts = "", 0
    while attempts < 3:
        attempts += 1
        proc = subprocess.run(cmd, capture_output=True, text=True,
                              stdin=subprocess.DEVNULL)
        if proc.returncode == 0 and proc.stdout.strip():
            info = proc.stdout.strip()
            break
    if not info:
        return None

    text_sel = bmp_sel = any_sel = None
    for line in info.splitlines():
        parts = [p for p in line.split(",")]
        if not parts or not parts[0]:
            continue
        idx = int(parts[0]); codec = parts[1] if len(parts) > 1 else ""
        lang = parts[2] if len(parts) > 2 else ""
        if any_sel is None:
            any_sel = idx
        if lang == language and text_sel is None:
            if codec in TEXT_SUB_CODECS:
                text_sel = idx
            elif bmp_sel is None:
                bmp_sel = idx

    if text_sel is not None:
        return text_sel, "text"
    if bmp_sel is not None:
        return bmp_sel, "bitmap"
    return (any_sel, "first") if any_sel is not None else None


def extract_to_srt(video: Path, stream_index: int) -> Path | None:
    """Extract the given subtitle stream to a temporary .srt file."""
    tmp = Path(tempfile.mkdtemp(prefix="titra-")) / "subs.srt"
    ok, err = _run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
                    "-nostdin", "-i", str(video),
                    "-map", f"0:{stream_index}", str(tmp)])
    return tmp if ok == 0 else None