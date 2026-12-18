# ----------------------------------------------------------------------------
# src/titra/cli.py
# ----------------------------------------------------------------------------

import argparse
import sys
from pathlib import Path

from . import __version__
from .pipeline import run


def main(argv=None):
    ap = argparse.ArgumentParser(
        prog="titra",
        description="Extract subtitles from videos and translate them.")
    ap.add_argument("paths", nargs="+", type=Path,
                    help=".srt files, video files (.mkv/.mp4/.avi) or folders")
    ap.add_argument("--from", dest="source", default="en", metavar="LANG",
                   help="source language (default: en)")
    ap.add_argument("--to", dest="target", default="fr", metavar="LANG",
                   help="target language (default: fr)")
    ap.add_argument("--engine", choices=["argos", "deepl", "llm", "anthropic"], default="argos",
                   help="translation engine (default: argos, offline)")
    ap.add_argument("--version", action="version",
                   version=f"titra {__version__}")
    args = ap.parse_args(argv)

    run(args.paths, args.source, args.target, args.engine)


if __name__ == "__main__":
    main()
