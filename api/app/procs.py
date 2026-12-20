"""Como iniciar outro processo do próprio Paradgma.

No código-fonte é `python -m app <comando>`; no Paradgma.exe é o próprio .exe
com o comando (não existe `python -m` dentro dele).
"""

from __future__ import annotations

import sys

from app.core.config import is_frozen


def self_command(*args: str) -> list[str]:
    if is_frozen():
        return [sys.executable, *args]
    return [sys.executable, "-m", "app", *args]
