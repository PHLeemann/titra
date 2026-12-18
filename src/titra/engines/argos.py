# ----------------------------------------------------------------------------
# src/titra/engines/argos.py
# ----------------------------------------------------------------------------

"""Argos Translate backend — offline, free. Includes the fixes earned the
hard way on argostranslate 1.10: package-level install check, function
API, smoke test, cached-zip emergency re-registration."""

import shutil
import sys
from pathlib import Path


def _ensure_package_installed(source: str, target: str) -> None:
    import argostranslate.package

    installed = {(p.from_code, p.to_code)
                 for p in argostranslate.package.get_installed_packages()}
    if (source, target) in installed:
        return
    print(f"Downloading {source}->{target} translation package "
          "(one time only)...")
    argostranslate.package.update_package_index()
    pkgs = [p for p in argostranslate.package.get_available_packages()
            if p.from_code == source and p.to_code == target]
    if not pkgs:
        sys.exit(f"No {source}->{target} package in the Argos index.")
    argostranslate.package.install_from_path(pkgs[0].download())


class ArgosEngine:
    name = "argos"
    
    def describe(self) -> str:
        return f"offline · {self._src} -> {self._tgt}. Translation might take some time. Please be patient."

    def __init__(self, source: str, target: str):
        import argostranslate.translate   # fails if extra not installed
        self._src, self._tgt = source, target
        _ensure_package_installed(source, target)
        try:                                # smoke test (proved on 1.10)
            out = self._t("Hello world")
            if not (out and out.strip()):
                raise RuntimeError("empty translation")
        except Exception:
            self._emergency_reinstall(source, target)
            out = self._t("Hello world")
            if not (out and out.strip()):
                sys.exit("Argos engine not working after reinstall.")

    def _t(self, text: str) -> str:
        import argostranslate.translate
        return argostranslate.translate.translate(text, self._src, self._tgt)

    def _emergency_reinstall(self, source: str, target: str) -> None:
        """Known 1.10 quirk: fresh process may not expose the installed
        pair. Re-register from a locally cached zip (no re-download)."""
        import argostranslate.package
        cache = (Path.home() / ".cache" / "titra"
                 / f"translate-{source}_{target}.argosmodel")
        if not cache.exists():
            cache.parent.mkdir(parents=True, exist_ok=True)
            argostranslate.package.update_package_index()
            pkgs = [p for p in argostranslate.package.get_available_packages()
                    if p.from_code == source and p.to_code == target]
            if not pkgs:
                return
            shutil.move(str(pkgs[0].download()), str(cache))
        argostranslate.package.install_from_path(str(cache))

    def translate_texts(self, texts, on_progress=None):
        def report(i):
            if on_progress and (i % 100 == 0 or i == len(texts)):
                on_progress(i, len(texts))

        report(0)                       # shows "starting" immediately
        result = []
        for i, t in enumerate(texts, 1):
            result.append(self._t(t))
            report(i)
        return result


def create(source: str, target: str) -> ArgosEngine:
    return ArgosEngine(source, target)