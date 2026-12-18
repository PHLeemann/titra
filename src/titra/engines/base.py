# ----------------------------------------------------------------------------
# src/titra/engines/base.py
# ----------------------------------------------------------------------------

from typing import Protocol


class Engine(Protocol):
    """A translation engine turns a batch of subtitle texts into
    translations, preserving count and order."""

    name: str
    
    
    def describe(self) -> str:
        ...
        
    def translate_texts(self, texts: list[str],
                        on_progress: Optional[Callable[[int, int], None]] = None
                        ) -> list[str]:
        ...