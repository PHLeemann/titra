# ----------------------------------------------------------------------------
# src/titra/pipeline.py
# ----------------------------------------------------------------------------

"""Collection + batch translation, ported from the zsh pipeline.
Nothing is translated while walking files: everything is queued, then one
engine instance translates the whole batch."""

import sys
from pathlib import Path

from .engines import get_engine
from .media import VIDEO_EXTS, extract_to_srt, pick_subtitle_stream
from .srt import parse_srt, write_srt


def log(msg: str) -> None:
    print(msg, file=sys.stderr)


def _out_path(base: Path, target_lang: str) -> Path:
    return base.with_name(f"{base.stem}-{target_lang}.srt")


def collect_jobs(paths: list[Path], target_lang: str) -> list[tuple[Path, Path]]:
    """Returns (input_srt, output_srt) pairs."""
    jobs: list[tuple[Path, Path]] = []
    own_suffix = f"-{target_lang}.srt"

    for path in paths:
        if path.is_dir():
            videos, srts = [], []
            for f in sorted(path.rglob("*")):
                if not f.is_file():
                    continue
                if f.suffix.lower() == ".srt" and not f.name.endswith(own_suffix):
                    srts.append(f)
                elif f.suffix.lower() in VIDEO_EXTS:
                    videos.append(f)
            # Pass 1: standalone .srt files
            jobs.extend((s, _out_path(s, target_lang)) for s in srts)
            # Pass 2: videos (skip those whose sibling .srt pass 1 covers)
            for v in videos:
                out = _out_path(v, target_lang)
                if out.exists():
                    log(f"    skip {v.name}: output exists")
                    continue
                if v.with_suffix(".srt").exists():
                    log(f"    skip {v.name}: sibling .srt covers it")
                    continue
                sel = pick_subtitle_stream(v)
                if sel is None:
                    log(f"    skip {v.name}: no subtitle track")
                    continue
                stream, kind = sel
                if kind == "bitmap":
                    log(f"    skip {v.name}: image subtitles (needs OCR)")
                    continue
                if kind == "first":
                    log(f"    note {v.name}: no 'eng' tag, using track 1")
                tmp = extract_to_srt(v, stream)
                if tmp is None:
                    log(f"    ERROR {v.name}: extraction failed")
                    continue
                jobs.append((tmp, out))
        elif path.is_file():
            out = _out_path(path, target_lang)
            if path.suffix.lower() == ".srt":
                jobs.append((path, out))
            elif path.suffix.lower() in VIDEO_EXTS:
                sel = pick_subtitle_stream(path)
                if sel is None:
                    log(f"    skip {path.name}: no subtitle track")
                    continue
                stream, kind = sel
                if kind == "bitmap":
                    log(f"    skip {path.name}: image subtitles (needs OCR)")
                    continue
                tmp = extract_to_srt(path, stream)
                if tmp is None:
                    log(f"    ERROR {path.name}: extraction failed")
                    continue
                jobs.append((tmp, out))
            else:
                log(f"    skip {path.name}: unsupported type")
        else:
            log(f"Not found: {path}")

    # Drop jobs whose output already exists.
    return [(i, o) for i, o in jobs if not o.exists()]


def run(paths: list[Path], source_lang: str, target_lang: str,
        engine_name: str) -> None:
    jobs = collect_jobs(paths, target_lang)
    if not jobs:
        log("Nothing to do.")
        return

    engine = get_engine(engine_name, source_lang, target_lang)
    log(f"-- Translating {len(jobs)} file(s) with '{engine.name}' --")
    log(f"     {engine.describe()}")

    failed = 0
    for i, (inp, outp) in enumerate(jobs, 1):
        log(f"[{i}/{len(jobs)}] {inp.name}")
        
        def progress(done: int, total: int, _i=i) -> None:
            log(f"    ... {done}/{total} cues")
            
        try:
            cues = parse_srt(inp)
            translated = engine.translate_texts([c.text for c in cues], on_progress=progress)
            for c, t in zip(cues, translated):
                c.text = t
            write_srt(cues, outp)
            log(f"    OK: {outp.name} ({len(cues)} cues)")
        except Exception as e:
            log(f"    ERROR: {e}")
            failed += 1

    if failed:
        sys.exit(f"WARNING: {failed}/{len(jobs)} file(s) failed")
    log(f"All {len(jobs)} file(s) translated.")
