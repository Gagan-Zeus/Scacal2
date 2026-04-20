"""Top-level package for the scientific calculator."""

from __future__ import annotations

from importlib.metadata import PackageNotFoundError, version

try:
    __version__ = version("scicalc")
except PackageNotFoundError:
    # Fallback for local, editable, or source-only execution where package metadata
    # may not be available.
    __version__ = "0.1.0"

__all__ = ["__version__"]