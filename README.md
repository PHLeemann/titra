# titra

Extract embedded subtitles from video files and translate SRT subtitles —
offline, with a dedicated translation service, or with an LLM.

`titra` walks your files and folders, pulls English (or any) subtitle
tracks out of `.mkv` / `.mp4` / `.avi` videos, translates them, and writes
`<name>-<lang>.srt` files next to each source. Plain `.srt` files are
translated directly.

## Requirements

- Python 3.9+
- [`ffmpeg`](https://ffmpeg.org) (includes `ffprobe`) — install with
  Homebrew (`brew install ffmpeg`) or your package manager

## Installation

Install with [pipx](https://pipx.pypa.io) (recommended — no venv to manage):

```bash
pipx install 'titra[argos]'        # offline engine (default)
pipx install 'titra[argos,llm]'    # + generic (gemini) LLM engine
pipx install 'titra[deepl]'        # + DeepL
pipx install 'titra[anthropic]'    # + Anthropic (Claude)
```

Mix extras as you like. On first use, the argos engine downloads the
offline translation model for your language pair (~150 MB, one time only).

## Usage

```bash
titra ~/Movies/SomeSeries/          # all videos and .srt files inside
titra Movie.mkv                     # one video
titra subtitles.srt                 # one subtitle file
titra Movie.mkv extras.srt          # mix freely
```

Options:

```text
--from LANG    source language          (default: en)
--to LANG      target language          (default: fr)
--engine NAME  argos | llm | deepl | anthropic   (default: argos)
--version      show version
```

Output files are written next to each source with the target-language
suffix: `Movie.mkv` → `Movie-fr.srt`. Existing outputs are never
overwritten — delete them to re-run.

### How it processes folders

1. Every `.srt` file is translated first (skipping titra's own
   `-<lang>.srt` outputs).
2. Every video is then processed: if a sibling `.srt` with the same name
   exists, the video is skipped (its subtitles were handled in step 1);
   otherwise the embedded subtitle track is extracted and translated.

Image-based subtitle tracks (PGS / VobSub) are not supported — they would
require OCR.

## Translation engines

| Engine | Online? | Cost | Quality | One-line summary |
|---|---|---|---|---|
| `argos` (default) | Offline | Free | Decent | Runs locally, no account, no key |
| `llm` | Yes | Free tier by default | Good | Gemini by default; any OpenAI-compatible provider |
| `deepl` | Yes | Free tier (1,000k chars) | Excellent | Dedicated translation service, very fast |
| `anthropic` | Yes | Pay per use | Excellent | Premium option, Claude models |

Every hosted engine checks its credentials and connection **before**
translating anything: with a missing key or an unreachable provider,
`titra` fails fast with a hint instead of stopping mid-run.

### `argos` — offline, free, no account

Uses [Argos Translate](https://github.com/argosopentech/argos-translate).
Nothing leaves your machine and no key is needed. The translation model for
your language pair is downloaded on first use (~150 MB).

### `llm` — generic OpenAI-compatible engine (Gemini by default)

Speaks the OpenAI chat-completions protocol, which means it works with
many providers. By default it targets **Google Gemini's free tier**:

```bash
export LLM_API_KEY=<your Google AI Studio key>   # free: aistudio.google.com
titra Movie.mkv --engine llm
```

Any other OpenAI-compatible provider works by changing two variables:

```bash
export LLM_BASE_URL=<provider endpoint>
export LLM_MODEL=<model name>
export LLM_API_KEY=<provider key>
```

Examples:

| Provider | `LLM_BASE_URL` | `LLM_MODEL` | Notes |
|---|---|---|---|
| Gemini (default) | *(set automatically)* | *(set automatically)* | Free tier |
| Groq | `https://api.groq.com/openai/v1` | e.g. `llama-3.3-70b-versatile` | Free tier, very fast |
| Ollama (local) | `http://localhost:11434/v1` | e.g. `llama3.2` | Free, offline, any dummy key |
| Proton Lumo API | `https://lumo-api.proton.me/v1` | `lumo-lite` | Included with paid Proton plans |
| OpenAI | `https://api.openai.com/v1` | e.g. `gpt-4o-mini` | Paid |

Note: subtitle text is sent to the configured provider. For fully offline
processing, use `argos` or the LLM engine pointed at a local Ollama.

### `deepl` — dedicated translation service

Best translation quality and speed of all hosted engines. The free tier
allows 1,000,000 characters — roughly two full TV season of
subtitles.

1. Create a free API key: [deepl.com/pro-api](https://www.deepl.com/pro-api)
   (free keys end in `:fx`)
2. Run:

```bash
export DEEPL_API_KEY=<your key>
titra Movie.mkv --engine deepl
```

The correct endpoint (free vs. pro) is chosen automatically from your
key. If the quota runs out, `titra` tells you clearly
instead of failing mysteriously.

### `anthropic` — Claude models (premium)

Pay-per-use via the Anthropic API:

```bash
export ANTHROPIC_API_KEY=sk-ant-...
titra Movie.mkv --engine anthropic
```

Get a key from
[platform.claude.com](https://platform.claude.com). Add the `export`
line to your `~/.zshrc` (or `~/.bashrc`) to make any of these keys
permanent.

Notes:

- Requires a paid Anthropic account with credit.
- An API key is currently **required**. The Claude platform also offers a
  CLI sign-in (`ant`) that avoids long-lived keys, but the Python SDK
  does not yet pick up CLI credentials automatically — support may
  arrive in a future SDK release. Until then, use the
  `ANTHROPIC_API_KEY` environment variable.

## Notes

- Video files in a folder with an existing same-name `.srt` are treated
  as "subtitles already provided" — handy for videos whose subtitles you
  downloaded separately.
- Text-format embedded subtitles (SubRip, ASS/SSA, WebVTT, mov_text)
  are converted to SRT automatically during extraction.

## project layout
```
 titra/
 ├── pyproject.toml
 ├── README.md
 └── src/
     └── titra/
         ├── __init__.py
         ├── cli.py            # argparse entry point
         ├── pipeline.py       # orchestration: walk, queue, batch-translate
         ├── media.py          # ffprobe/ffmpeg: stream pick + extraction
         ├── srt.py            # SRT parse / write
         └── engines/
             ├── __init__.py   # get_engine(): lazy factory
             ├── anthropic.py  # Anthropic backend                (extra: [anthropic])
             ├── argos.py      # argostranslate backend           (extra: [argos])
             ├── base.py       # Engine interface
             ├── deepl.py      # deepl backend                    (extra: [deepl])
             └── llm.py        # generic (geimini) llm backend    (extra: [llm])
```

## License

MIT
