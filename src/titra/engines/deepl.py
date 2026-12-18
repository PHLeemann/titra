# ============================================================================
# src/titra/engines/deepl.py
#
# DeepL translation engine — dedicated MT service (best quality per
# character of all titra engines). Free tier: 1,000,000 characters,
# requires a (free) API key: https://www.deepl.com/pro-api
#
# Configuration:
#   DEEPL_API_KEY   required. Free keys end with ':fx' — the engine
#                  automatically selects the matching endpoint.
#
# Protocol notes:
#   - Auth: 'Authorization: DeepL-Auth-Key <key>' header.
#   - One request may carry up to 50 text segments; we batch by 50
#     (and stay under the ~128 KiB request limit for subtitle-sized cues).
#   - Target-language quirks: 'en' must be regionalized (EN-US), as must
#     'pt' (PT-BR). Others map by uppercasing.
#   - Quota exhaustion is signaled by HTTP 456 (Quota exceeded) —
#     distinct from 429 (rate limit).
# ============================================================================

import os
import sys

BATCH_SIZE = 50     # max text segments per DeepL request


def _endpoint_for_key(key: str) -> str:
    if key.endswith(":fx"):
        return "https://api-free.deepl.com/v2"
    return "https://api.deepl.com/v2"


def _target_lang(code: str) -> str:
    """Map titra language codes to DeepL target codes."""
    code = code.upper()
    # DeepL requires regional variants for these targets.
    if code == "EN":
        return "EN-US"
    if code == "PT":
        return "PT-BR"
    return code


class DeePLEngine:
    name = "deepl"

    def __init__(self, source: str, target: str):
        try:
            import requests
        except ImportError:
            sys.exit("The 'deepl' engine is not installed.\n"
                     "  pipx inject titra requests   (or reinstall: "
                     "pipx install 'titra[deepl]')")
        self._requests = requests

        key = os.environ.get("DEEPL_API_KEY")
        if not key:
            sys.exit("No DeepL API key found. Set DEEPL_API_KEY.\n"
                     "  Free tier (500k chars/month): "
                     "https://www.deepl.com/pro-api\n"
                     "  export DEEPL_API_KEY=<your key>")
        self._key = key
        self._base = _endpoint_for_key(key)
        self._tgt = _target_lang(target)
        self._src = source.upper() or None     # None lets DeepL auto-detect
        self._timeout = (10, 60)

        # Smoke test: fail fast on bad key / quota / bad language code.
        self._translate_batch(["Hello world."])

    # ------------------------------------------------------------------
    def describe(self) -> str:
        host = self._base.split("//", 1)[-1].split("/")[0]
        tier = "free" if host.startswith("api-free") else "pro"
        return f"DeepL · {tier} tier · -> {self._tgt}"

    # ------------------------------------------------------------------
    def _translate_batch(self, texts: list[str]) -> list[str]:
        import json

        data = [("text", t) for t in texts]
        data.append(("target_lang", self._tgt))
        if self._src:
            data.append(("source_lang", self._src))

        try:
            resp = self._requests.post(
                f"{self._base}/translate",
                headers={"Authorization": f"DeepL-Auth-Key {self._key}"},
                data=data, timeout=self._timeout)
        except self._requests.RequestException as e:
            raise RuntimeError(f"transport error: {e}") from e

        if resp.status_code == 403:
            sys.exit("DeepL: authentication failed (403). Check DEEPL_API_KEY.")
        if resp.status_code == 456:
            sys.exit("DeepL: monthly quota exceeded (456).\n"
                     "  Free tier allows 500,000 characters/month.")
        if resp.status_code == 429:
            raise RuntimeError("rate limited (429) — try again shortly")
        if resp.status_code == 400:
            sys.exit(f"DeepL: bad request (400): {resp.text[:300]}\n"
                     f"  (Is '{self._tgt}' a valid target language?)")
        if resp.status_code != 200:
            sys.exit(f"DeepL: HTTP {resp.status_code}: {resp.text[:300]}")
        try:
            out = resp.json()["translations"]
            return [t["text"] for t in out]
        except (KeyError, ValueError) as e:
            raise RuntimeError(f"unexpected response shape: {e}") from e

    # ------------------------------------------------------------------
    def translate_texts(self, texts, on_progress=None):
        result: list[str] = []
        done = 0
        for i in range(0, len(texts), BATCH_SIZE):
            chunk = texts[i:i + BATCH_SIZE]

            # up to 3 attempts per batch (429 backoff)
            for attempt in range(3):
                try:
                    translated = self._translate_batch(chunk)
                    break
                except RuntimeError as e:
                    if attempt == 2:
                        raise
                    import time
                    time.sleep(10 * (attempt + 1))

            result.extend(translated)
            done += len(chunk)
            if on_progress:
                on_progress(done, len(texts))
        return result


def create(source: str, target: str) -> DeePLEngine:
    return DeePLEngine(source, target)
