# ----------------------------------------------------------------------------
# src/titra/srt.py
# ----------------------------------------------------------------------------

# SRT parse / write

import re
from dataclasses import dataclass
from pathlib import Path


@dataclass
class Cue:
    header: str        # index line
    timing: str        # timestamp line
    text: str          # one or more lines of subtitle text

    def render(self) -> str:
        return f"{self.header}\n{self.timing}\n{self.text}"


def parse_srt(path: Path) -> list[Cue]:
    content = path.read_text(encoding="utf-8", errors="replace")
    blocks = re.split(r"\n\s*\n", content.strip())
    cues = []
    for block in blocks:
        lines = block.split("\n")
        if len(lines) < 3 or "-->" not in lines[1]:
            continue                      # tolerate junk blocks
        cues.append(Cue(header=lines[0], timing=lines[1],
                        text="\n".join(lines[2:])))
    return cues


def write_srt(cues: list[Cue], path: Path) -> None:
    path.write_text("\n\n".join(c.render() for c in cues) + "\n",
                    encoding="utf-8")