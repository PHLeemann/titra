# ----------------------------------------------------------------------------
# src/titra/engines/__init__.py
# ----------------------------------------------------------------------------

import importlib
import sys


def get_engine(name: str, source: str, target: str) -> "Engine":
    """Lazy factory: only imports the module for the requested engine."""
    if name not in ("argos", "deepl", "llm", "anthropic"):
        sys.exit(f"Unknown engine '{name}' (choose: argos, deepl, llm, anthropic)")
    try:
        mod = importlib.import_module(f"titra.engines.{name}")
    except ImportError:
        sys.exit(
            f"The '{name}' engine is not installed.\n"
            f"  pipx install 'titra[{name}]'\n"
            f"(or: pip install 'titra[{name}]')"
        )
    return mod.create(source, target)