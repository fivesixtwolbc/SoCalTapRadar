"""Generic adapter for brewery-built tap pages.

Order of attack:
 1. If venue['selector'] is set, treat each match as one beer entry.
 2. Otherwise look for common beer-card containers.
 3. Otherwise heading-based extraction: each h2-h5 (or <strong>) inside <main> is a
    beer name, and the following sibling text provides style / ABV / brewery.
Guest attribution: "by <Brewery>" / "from <Brewery>" / "- <Brewery>".
"""
from __future__ import annotations

import re

from bs4 import BeautifulSoup

from ..normalizer import clean_text, extract_abv, is_noise_item
from .base import TapItem

COMMON_ITEM_SELECTORS = (
    ".beer, .beer-item, .beer-card, .tap, .tap-item, .menu-item, .drink, .product, "
    "[class*='beer-list'] li, [class*='tap-list'] li, [class*='taplist'] li, [class*='on-tap'] li"
)
BY_RE = re.compile(r"\b(?:by|from)\s+([A-Z][\w'&.\- ]{2,50})$", re.I)
NON_BEER = re.compile(
    r"\b(t-?shirt|hoodie|hat|glass(?:ware)?|sticker|gift|merch|crowler|growler fill|pretzel|pizza|taco|burger|"
    r"sandwich|salad|fries|wings|nachos|wine|cocktail|margarita|kombucha|soda|coffee|water|seltzer)\b",
    re.I,
)
STYLE_HINT = re.compile(
    r"\b(ipa|pale ale|lager|pils|stout|porter|sour|gose|saison|wheat|hefe|kolsch|k[öo]lsch|amber|brown|blonde|"
    r"barleywine|bock|dubbel|tripel|quad|cream ale|helles|dunkel|hazy|neipa|dipa|apa|ale|cider)\b",
    re.I,
)


def parse(html: str, venue: dict) -> list[TapItem]:
    soup = BeautifulSoup(html, "lxml")
    for t in soup(["script", "style", "nav", "header", "footer", "noscript", "svg", "form"]):
        t.decompose()

    sel = venue.get("selector")
    nodes = soup.select(sel) if sel else soup.select(COMMON_ITEM_SELECTORS)
    items: list[TapItem] = []
    if nodes:
        for n in nodes:
            if n.select(sel or COMMON_ITEM_SELECTORS) and n.name != "li":
                # container of containers
                continue
            it = _from_block(n, venue)
            if it:
                items.append(it)
    if not items:
        items = _from_headings(soup, venue)
    return _dedupe(items)


def _split_lines(node) -> list[str]:
    text = node.get_text("\n")
    return [clean_text(l) for l in text.split("\n") if clean_text(l)]


def _from_block(node, venue: dict) -> TapItem | None:
    lines = _split_lines(node)
    if not lines:
        return None
    return _build(lines[0], lines[1:], venue)


def _from_headings(soup, venue: dict) -> list[TapItem]:
    root = soup.select_one("main, #main, .content, article") or soup.body or soup
    out: list[TapItem] = []
    for h in root.select("h2, h3, h4, h5, strong"):
        name = clean_text(h.get_text(" "))
        if not name or is_noise_item(name):
            continue
        detail_lines: list[str] = []
        sib = h.find_next_sibling()
        hops = 0
        while sib is not None and sib.name not in {"h1", "h2", "h3", "h4", "h5"} and hops < 3:
            detail_lines += _split_lines(sib)
            sib = sib.find_next_sibling()
            hops += 1
        # A heading with no style/ABV hint nearby is probably a section title, not a beer.
        blob = " ".join(detail_lines + [name])
        if not (STYLE_HINT.search(blob) or extract_abv(blob)):
            continue
        it = _build(name, detail_lines, venue)
        if it:
            out.append(it)
    return out


def _build(name_line: str, detail_lines: list[str], venue: dict) -> TapItem | None:
    name = re.sub(r"^\s*\d+\s*[.)-]\s*", "", clean_text(name_line))
    brewery = None

    # "Beer Name - Brewery" / "Beer Name by Brewery"
    m = BY_RE.search(name)
    if m:
        brewery = clean_text(m.group(1))
        name = clean_text(name[: m.start()]).rstrip("-–—, ")
    if not name or is_noise_item(name) or NON_BEER.search(name):
        return None

    style = None
    notes: list[str] = []
    abv = extract_abv(name_line)
    for ln in detail_lines:
        if is_noise_item(ln) and not STYLE_HINT.search(ln):
            continue
        if abv is None:
            abv = extract_abv(ln, allow_bare=True)
        bm = BY_RE.search(ln)
        if bm and brewery is None:
            brewery = clean_text(bm.group(1))
            continue
        if style is None and STYLE_HINT.search(ln) and len(ln) <= 50:
            style = re.sub(r"\s*[|•·]\s*\d.*$", "", ln)
            style = re.sub(r"\d{1,2}(?:\.\d)?\s*%.*$", "", style).strip(" -–—,|•")
            continue
        if len(ln) <= 140 and not re.fullmatch(r"[\d.%\s$]+", ln):
            notes.append(ln)

    house = clean_text(venue.get("brewery") or venue.get("name", "")).lower().split(" ")[0]
    is_guest = bool(brewery and house and house not in brewery.lower() and not venue.get("is_taproom_only"))
    return TapItem(
        beer=name, brewery=brewery, is_guest=is_guest, raw_style=style or None, abv=abv,
        notes=" · ".join(notes[:2]) or None,
    )


def _dedupe(items: list[TapItem]) -> list[TapItem]:
    seen: set[str] = set()
    out = []
    for it in items:
        k = it.beer.lower()
        if k not in seen:
            seen.add(k)
            out.append(it)
    return out
