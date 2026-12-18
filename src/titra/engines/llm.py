# ============================================================================
# src/titra/engines/llm.py
#
# Generic OpenAI-compatible LLM engine.
#
# Speaks the OpenAI chat-completions protocol (POST {base_url}/chat/
# completions), which is supported by Google Gemini, OpenAI, Groq,
# OpenRouter, DeepSeek, Qwen (compat mode), Mistral, Ollama, LM Studio,
# the Proton Lumo API, and many others.
#
# Configuration via environment variables:
#   LLM_API_KEY   (required for hosted providers; ignored by local ones
#                  like Ollama — any dummy value works there)
#   LLM_BASE_URL  (default: Google Gemini's OpenAI-compatible endpoint)
#   LLM_MODEL     (default: gemini-2.0-flash)
#
# Defaults = the Gemini free tier, so `titra --engine llm` works out
# of the box for anyone with a (free) Google AI API key.
# ============================================================================

import os
import sys

DEFAULT_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/openai"
DEFAULT_MODEL = "gemini-3.8-flash"
BATCH_SIZE = 25     # cues per request — tune per provider limits later


class LLMEngine:
    name = "llm"

    def __init__(self, source: str, target: str, model: str | None = None):
        try:
            import requests
        except ImportError:
            sys.exit("The 'llm' engine is not installed.\n"
                     "  pipx inject titra requests   (or reinstall: "
                     "pipx install 'titra[llm]')")

        self._base_url = os.environ.get("LLM_BASE_URL", DEFAULT_BASE_URL)
        self._model = model or os.environ.get("LLM_MODEL", DEFAULT_MODEL)
        self._src, self._tgt = source, target
        self._timeout = (10, 60) # (connect, read)

        key = os.environ.get("LLM_API_KEY")
        if not key:
            sys.exit("No LLM API key found. Set LLM_API_KEY.\n"
                     "  e.g. (Gemini, free tier): export LLM_API_KEY=<your Google AI key>\n"
                     "  other providers: also set LLM_BASE_URL and LLM_MODEL.\n"
                     "  local models (Ollama): export LLM_BASE_URL=http://localhost:11434/v1\n"
                     "                        and LLM_API_KEY=ollama")

        self._session = requests.Session()
        self._session.headers.update({
            "Authorization": f"Bearer {key}",
            "Content-Type": "application/json",
        })

        # Smoke test: fail fast on bad key / wrong endpoint / bad model.
        try:
            self._chat("Reply with exactly: OK")
        except requests.RequestException as e:
            sys.exit("LLM engine: could not reach the provider.\n"
                     f"  {e}\n"
                     "  Check your network / VPN / firewall (Little Snitch, Lulu?),\n"
                     f"  and that LLM_BASE_URL ('{self._base_url}') is correct.")

    def describe(self) -> str:
        host = self._base_url.split("//", 1)[-1].split("/")[0]
        return f"LLM · {host} · model: {self._model}"

    # ------------------------------------------------------------------
    def _chat(self, user_text: str) -> str:
        import requests as rq

        payload = {
            "model": self._model,
            "messages": [{"role": "user", "content": user_text}],
        }
        resp = self._session.post(
            f"{self._base_url.rstrip('/')}/chat/completions",
            json=payload, timeout=self._timeout)

        if resp.status_code == 401:
            sys.exit("LLM engine: authentication failed (401). Check LLM_API_KEY "
                     "matches your provider.")
        if resp.status_code == 404:
            sys.exit(f"LLM engine: endpoint not found (404). Check LLM_BASE_URL "
                     f"('{self._base_url}') and LLM_MODEL ('{self._model}').")
        if resp.status_code == 429:
            raise RuntimeError("rate limited (429) — try again shortly")
        if resp.status_code != 200:
            sys.exit(f"LLM engine: HTTP {resp.status_code}: "
                     f"{resp.text[:300]}")
        try:
            return resp.json()["choices"][0]["message"]["content"]
        except (KeyError, IndexError, rq.JSONDecodeError) as e:
            raise RuntimeError(f"unexpected response shape: {e}") from e

    # ------------------------------------------------------------------
    def _translate_batch(self, texts: list[str]) -> list[str]:
        numbered = "\n".join(
            f"{i + 1}. {t.replace(chr(10), ' / ')}"
            for i, t in enumerate(texts))
        prompt = (
            f"Translate each numbered subtitle cue from "
            f"{self._src} to {self._tgt}.\n"
            f"Keep the numbering (one line per cue, format: 'n. translation').\n"
            f"Do not merge, split or reorder cues. Translate only.\n\n"
            f"{numbered}"
        )
        msg = self._chat(prompt)

        out: dict[int, str] = {}
        for line in msg.splitlines():
            line = line.strip()
            if not line or "." not in line[:4]:
                continue
            num, _, rest = line.partition(".")
            if num.strip().isdigit():
                out[int(num.strip())] = rest.strip()
        return [out.get(i + 1, "") for i in range(len(texts))]

    # ------------------------------------------------------------------
    def translate_texts(self, texts, on_progress=None):
        result: list[str] = []
        done = 0
        for i in range(0, len(texts), BATCH_SIZE):
            chunk = texts[i:i + BATCH_SIZE]

            # up to 3 attempts per batch (rate limits are common on
            # free tiers); individual miss-slots retried one by one.
            for attempt in range(3):
                try:
                    translated = self._translate_batch(chunk)
                    break
                except RuntimeError as e:
                    if attempt == 2:
                        raise
                    import time
                    time.sleep(10 * (attempt + 1))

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
