# ----------------------------------------------------------------------------
# src/titra/engines/llm.py
# ----------------------------------------------------------------------------

"""Anthropic-based backend. Sends subtitle cues in batches so the model
gets context and the request count stays low. Requires ANTHROPIC_API_KEY."""

import os
import sys

DEFAULT_MODEL = "claude-sonnet-4-5"
BATCH_SIZE = 25     # cues per request — tune later


class LLMEngine:
    name = "llm"

    def describe(self) -> str:
        return f"Anthropic API · model: {self._model}"

    def __init__(self, source: str, target: str, model: str | None = None):
        try:
            import anthropic
        except ImportError:
            sys.exit("The 'llm' engine is not installed.\n"
                     "  pipx inject titra anthropic")
        self._client = anthropic.Anthropic()   # SDK resolves credentials
                                               # (ANTHROPIC_API_KEY or ant CLI)
        self._src, self._tgt = source, target
        self._model = model or DEFAULT_MODEL

        # Smoke test: verifies credentials AND credit balance with a
        # ~1-cent-scale call, so failures surface now, not mid-season.
        try:
            self._client.messages.create(
                model=self._model, max_tokens=8,
                messages=[{"role": "user", "content": "Say OK."}],
            )
        except anthropic.AuthenticationError:
            sys.exit("No Claude credentials found. Either:\n"
                     "  export ANTHROPIC_API_KEY=...   (API key)\n"
                     "  or: brew install anthropics/tap/ant && ant  (CLI sign-in)")
        except TypeError as e:
            sys.exit("No Claude credentials found. Set your API key:\n"
                     "  export ANTHROPIC_API_KEY=sk-ant-...\n"
                     "(Get one at platform.claude.com → API keys)")
        except anthropic.APIStatusError as e:
            sys.exit(f"Claude API error during check: {e}")


    def _translate_batch(self, texts: list[str]) -> list[str]:
        numbered = "\n".join(f"{i+1}. {t.replace(chr(10), ' / ')}"
                             for i, t in enumerate(texts))
        prompt = (
            f"Translate each numbered subtitle cue from "
            f"{self._src} to {self._tgt}.\n"
            f"Keep the numbering (one line per cue, format: 'n. translation').\n"
            f"Do not merge, split or reorder cues. Translate only.\n\n"
            f"{numbered}"
        )
        msg = self._client.messages.create(
            model=self._model, max_tokens=4096,
            messages=[{"role": "user", "content": prompt}],
        ).content[0].text
        out = {}
        for line in msg.splitlines():
            line = line.strip()
            if not line or "." not in line[:4]:
                continue
            num, _, rest = line.partition(".")
            if num.strip().isdigit():
                out[int(num.strip())] = rest.strip()
        return [out.get(i + 1, "") for i in range(len(texts))]
        
    def translate_texts(self, texts, on_progress=None):
        result: list[str] = []
        done = 0
        for i in range(0, len(texts), BATCH_SIZE):
            chunk = texts[i:i + BATCH_SIZE]
            translated = self._translate_batch(chunk)
            # Retry cue-by-cue for any slot the batch response missed.
            for j, t in enumerate(translated):
                if not t:
                    translated[j] = self._translate_batch([chunk[j]])[0]
            result.extend(translated)
            done += len(chunk)
            if on_progress:
                on_progress(done, len(texts))
        return result


def create(source: str, target: str) -> LLMEngine:
    return LLMEngine(source, target)




