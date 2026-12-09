"""Adapter registry: maps venue.source_type to a parse function."""
from __future__ import annotations

from . import custom_html, taphunter, untappd
from .base import FetchError, TapItem, close_browser, fetch_html

ADAPTERS = {
    "untappd": untappd.parse,
    "taphunter": taphunter.parse,
    "custom_html": custom_html.parse,
}

__all__ = ["ADAPTERS", "FetchError", "TapItem", "close_browser", "fetch_html"]
