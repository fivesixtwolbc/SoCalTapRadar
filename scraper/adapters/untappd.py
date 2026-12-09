"""Untappd for Business verified/embedded venue menus.

Typical structure:
  <div class="menu-section">
    <div class="menu-section-header"><h4>Draft</h4></div>
    <ul class="menu-section-list">
      <li class="menu-item">
        <div class="beer-details">
          <h5><a class="track-click">1. Beer Name <em>Style</em></a></h5>
          <h6><span>Hazy IPA</span> <em>Brewery</em></h6>
          <h6><span>6.5% ABV • 40 IBU</span></h6>
"""
from __future__ import annotations

import re

from bs4 import BeautifulSoup

from ..normalizer import clean_text, extract_abv, is_noise_item
from .base import TapItem

NON_BEER_SECTIONS = re.compile(r"wine|cocktail|spirit|food|kombucha|cider|seltzer|soda|non-?alc|merch|water|coffee|snack", re.I)
GUEST_SECTIONS = re.compile(r"guest|rotating|visiting|friends", re.I)
TAPROOM_ONLY = re.compile(r"taproom only|tap room only|only at the taproom|taproom exclusive", re.I)


def parse(html: str, venue: dict) -> list[TapItem]:
    soup = BeautifulSoup(html, "lxml")
    for t in soup(["script", "style", "nav", "header", "footer", "noscript"]):
        t.decompose()

    items: list[TapItem] = []
    sections = soup.select(".menu-section") or [soup]
    for section in sections:
        head = section.select_one(".menu-section-header h3, .menu-section-header h4, .menu-section-header, h3, h4")
        section_name = clean_text(head.get_text(" ")) if head else ""
        if section_name and NON_BEER_SECTIONS.search(section_name) and not re.search(r"beer", section_name, re.I):
            continue
        section_is_guest = bool(GUEST_SECTIONS.search(section_name))

        for li in section.select(".menu-section-list li, li.menu-item"):
            item = _parse_li(li, venue, section_is_guest)
            if item:
                items.append(item)
    return items


def _parse_li(li, venue: dict, section_is_guest: bool) -> TapItem | None:
    details = li.select_one(".beer-details") or li
    name_el = details.select_one("h5 a, h5, .beer-name, .name")
    if not name_el:
        return None

    # Style is often an <em> inside the name heading; remove it from the name.
    style_in_name = None
    em = name_el.find("em")
    if em:
        style_in_name = clean_text(em.get_text(" "))
        em.extract()
    name = re.sub(r"^\s*\d+\s*[.)]\s*", "", clean_text(name_el.get_text(" ")))
    if not name or is_noise_item(name):
        return None

    h6s = details.select("h6")
    style = style_in_name
    brewery = None
    abv = None
    for h6 in h6s:
        txt = clean_text(h6.get_text(" "))
        if not txt:
            continue
        a = extract_abv(txt, allow_bare=True)
        if a is not None and abv is None:
            abv = a
        if h6.find("em") and brewery is None:
            brewery = clean_text(h6.find("em").get_text(" "))
        span = h6.find("span")
        if span and style is None and extract_abv(span.get_text(" "), allow_bare=True) is None:
            style = clean_text(span.get_text(" "))
    if brewery is None:
        b = details.select_one(".brewery, .brewery-name")
        brewery = clean_text(b.get_text(" ")) if b else None

    # Misc non-beer rows (no style, no ABV, no brewery) are dropped.
    if abv is None and not style and not brewery:
        return None

    blob = clean_text(li.get_text(" "))
    house = clean_text(venue.get("brewery") or venue.get("name", "")).lower()
    is_guest = section_is_guest or bool(
        brewery and house and house.split()[0] not in brewery.lower() and not venue.get("is_taproom_only")
    )
    if venue.get("is_taproom_only") and not TAPROOM_ONLY.search(blob):
        is_guest = section_is_guest

    return TapItem(beer=name, brewery=brewery, is_guest=is_guest, raw_style=style, abv=abv)
