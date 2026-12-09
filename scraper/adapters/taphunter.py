"""TapHunter pages / iframes (usually JS-rendered; set render_js=true on the venue).

Rendered markup varies by tenant. We look for structured containers first
(.tap-item, .beer, .tap, [class*=beer-name]) and fall back to heading/sibling
pairing inside the widget. Everything outside the widget is ignored.
"""
from __future__ import annotations

import re

from bs4 import BeautifulSoup

from ..normalizer import clean_text, extract_abv, is_noise_item
from .base import TapItem

ITEM_SELECTORS = ".tap-item, .tap-row, .beer-item, .beer, li.tap, .tap, [class*='beer-row'], [class*='tap-list-item']"
NAME_SELECTORS = ".beer-name, .name, [class*='beer-name'], [class*='title'], h2, h3, h4, strong"
STYLE_SELECTORS = ".style, .beer-style, [class*='style']"
BREWERY_SELECTORS = ".brewery, .brewery-name, [class*='brewery']"
ABV_SELECTORS = ".abv, [class*='abv']"


def _widget_scope(soup: BeautifulSoup):
    # Prefer the embedded iframe wrapper (added by fetch_html when render_js=True).
    frames = soup.select("div[data-iframe-src*='taphunter']")
    if frames:
        return frames[0]
    scope = soup.select_one("#taphunter, .taphunter, [class*='taphunter'], main, #content, body")
    return scope or soup


def parse(html: str, venue: dict) -> list[TapItem]:
    soup = BeautifulSoup(html, "lxml")
    for t in soup(["script", "style", "nav", "header", "footer", "noscript", "svg"]):
        t.decompose()
    scope = venue.get("selector") and soup.select_one(venue["selector"]) or _widget_scope(soup)

    items: list[TapItem] = []
    seen: set[str] = set()
    for el in scope.select(venue.get("item_selector") or ITEM_SELECTORS):
        # Skip containers that themselves contain other matched containers.
        if el.select(ITEM_SELECTORS):
            continue
        item = _parse_item(el, venue)
        if item and item.beer.lower() not in seen:
            seen.add(item.beer.lower())
            items.append(item)
    return items


def _first_text(el, selector: str) -> str | None:
    found = el.select_one(selector)
    return clean_text(found.get_text(" ")) if found else None


def _parse_item(el, venue: dict) -> TapItem | None:
    name = _first_text(el, NAME_SELECTORS)
    if not name:
        return None
    name = re.sub(r"^\s*\d+\s*[.)-]\s*", "", name)
    if is_noise_item(name):
        return None

    style = _first_text(el, STYLE_SELECTORS)
    brewery = _first_text(el, BREWERY_SELECTORS)
    abv_txt = _first_text(el, ABV_SELECTORS)
    abv = extract_abv(abv_txt, allow_bare=True) if abv_txt else extract_abv(clean_text(el.get_text(" ")))

    if style and style.lower() == name.lower():
        style = None
    if brewery and brewery.lower() == name.lower():
        brewery = None

    house = clean_text(venue.get("brewery") or venue.get("name", "")).lower().split(" ")[0]
    is_guest = bool(brewery and house and house not in brewery.lower() and not venue.get("is_taproom_only"))
    return TapItem(beer=name, brewery=brewery, is_guest=is_guest, raw_style=style, abv=abv)
