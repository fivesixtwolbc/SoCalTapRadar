"""Shared types and fetching for all adapters."""
from __future__ import annotations

import logging
from dataclasses import asdict, dataclass, field

import requests

log = logging.getLogger(__name__)

USER_AGENT = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 "
    "(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1 SoCalTapRadar/1.0"
)
DEFAULT_TIMEOUT = 25  # seconds


@dataclass
class TapItem:
    beer: str
    brewery: str | None = None
    is_guest: bool = False
    raw_style: str | None = None
    normalized_style: str | None = None
    style_tags: list[str] = field(default_factory=list)
    abv: float | None = None
    first_seen: str | None = None
    last_seen: str | None = None
    notes: str | None = None

    def to_dict(self) -> dict:
        return asdict(self)


class FetchError(Exception):
    """Raised when a page cannot be fetched or rendered."""


# ---------------------------------------------------------------------------
# Plain HTTP
# ---------------------------------------------------------------------------
def fetch_html(
    url: str,
    render_js: bool = False,
    wait_selector: str | None = None,
    timeout: int = DEFAULT_TIMEOUT,
) -> str:
    """Return page HTML. Uses requests by default, Playwright when render_js=True.

    When rendering, the HTML of every child iframe is appended (wrapped in a
    <div data-iframe-src="..."> element) so adapters can parse embedded widgets.
    """
    if render_js:
        return _renderer().render(url, wait_selector=wait_selector, timeout=timeout)
    try:
        resp = requests.get(
            url,
            headers={"User-Agent": USER_AGENT, "Accept-Language": "en-US,en;q=0.9"},
            timeout=timeout,
        )
        resp.raise_for_status()
    except requests.RequestException as exc:
        raise FetchError(f"{type(exc).__name__}: {exc}") from exc
    return resp.text


# ---------------------------------------------------------------------------
# Playwright (one browser per run, lazily started)
# ---------------------------------------------------------------------------
class _Renderer:
    def __init__(self) -> None:
        self._pw = None
        self._browser = None

    def _ensure(self) -> None:
        if self._browser:
            return
        try:
            from playwright.sync_api import sync_playwright
        except ImportError as exc:  # pragma: no cover
            raise FetchError("playwright not installed") from exc
        self._pw = sync_playwright().start()
        self._browser = self._pw.chromium.launch(headless=True)

    def render(self, url: str, wait_selector: str | None, timeout: int) -> str:
        self._ensure()
        context = self._browser.new_context(user_agent=USER_AGENT, viewport={"width": 1280, "height": 2000})
        page = context.new_page()
        try:
            page.goto(url, wait_until="domcontentloaded", timeout=timeout * 1000)
            try:
                page.wait_for_load_state("networkidle", timeout=15_000)
            except Exception:
                log.debug("networkidle timeout on %s (continuing)", url)
            if wait_selector:
                try:
                    page.wait_for_selector(wait_selector, timeout=10_000)
                except Exception:
                    log.warning("wait_selector %r not found on %s", wait_selector, url)
            parts = [page.content()]
            for frame in page.frames:
                if frame == page.main_frame:
                    continue
                try:
                    parts.append(f'<div data-iframe-src="{frame.url}">{frame.content()}</div>')
                except Exception:
                    log.debug("could not read iframe %s", frame.url)
            return "\n".join(parts)
        except Exception as exc:
            raise FetchError(f"render failed: {exc}") from exc
        finally:
            context.close()

    def close(self) -> None:
        if self._browser:
            self._browser.close()
        if self._pw:
            self._pw.stop()
        self._browser = self._pw = None


_RENDERER: _Renderer | None = None


def _renderer() -> _Renderer:
    global _RENDERER
    if _RENDERER is None:
        _RENDERER = _Renderer()
    return _RENDERER


def close_browser() -> None:
    if _RENDERER is not None:
        _RENDERER.close()
