"""Burn word-synced, highlighted captions into 9:16 videos from a known script."""


class CaptionError(Exception):
    """A user-facing failure; the CLI prints its message and exits non-zero."""
