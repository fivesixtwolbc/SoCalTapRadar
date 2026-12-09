"""Text cleanup, noise filtering, ABV extraction and style classification."""
from __future__ import annotations

import re

# ---------------------------------------------------------------------------
# Noise filtering
# ---------------------------------------------------------------------------
NOISE_EXACT = {
    "home", "menu", "menus", "about", "about us", "contact", "contact us", "shop", "store",
    "events", "event", "visit", "visit us", "order online", "order now", "gift cards", "gift card",
    "careers", "jobs", "login", "log in", "sign in", "sign up", "subscribe", "newsletter",
    "facebook", "instagram", "twitter", "x", "tiktok", "youtube", "yelp", "directions",
    "hours", "location", "locations", "reservations", "private events", "merch", "merchandise",
    "food", "food menu", "kitchen", "cocktails", "wine", "spirits", "non-alcoholic", "soft drinks",
    "draft", "drafts", "on tap", "tap list", "taplist", "beer", "beers", "cans", "bottles",
    "cans & bottles", "to go", "to-go", "growlers", "crowlers", "back to top", "skip to content",
    "read more", "learn more", "view all", "see more", "close", "search", "cart", "my account",
    "privacy policy", "terms of service", "terms & conditions", "accessibility", "sitemap",
}

NOISE_SUBSTRINGS = (
    "all rights reserved", "privacy policy", "terms of", "copyright", "©", "powered by",
    "website by", "site by", "must be 21", "21 and over", "21+ only", "please drink responsibly",
    "enjoy responsibly", "cookie", "subscribe to", "sign up for", "follow us", "get directions",
    "open daily", "happy hour", "gift card", "now hiring", "we are hiring", "call us",
    "tap list updated", "menu subject to change", "subject to change", "prices", "donate",
    "proceeds", "benefit", "all day", "reservation", "parking", "kids menu", "wi-fi", "wifi",
)

MAX_BEER_NAME_LEN = 90  # longer strings are marketing blurbs


def clean_text(s: str | None) -> str:
    if not s:
        return ""
    s = s.replace("\xa0", " ").replace("​", "")
    return re.sub(r"\s+", " ", s).strip(" \t\r\n|•·-–—")


def is_noise_item(text: str | None) -> bool:
    """True for navigation labels, legal/footer strings, phone/email/URLs, long blurbs."""
    t = clean_text(text)
    if not t or len(t) < 2:
        return True
    low = t.lower()
    if low in NOISE_EXACT:
        return True
    if len(t) > MAX_BEER_NAME_LEN:
        return True
    if any(sub in low for sub in NOISE_SUBSTRINGS):
        return True
    if re.search(r"https?://|www\.|@\w+\.\w+", low):
        return True
    if re.fullmatch(r"[\d\s().+-]{7,}", t):  # phone number
        return True
    if re.fullmatch(r"[\d\s$.,:/-]+", t):  # price / time only
        return True
    if re.search(r"\b(mon|tue|wed|thu|fri|sat|sun)[a-z]*\b.*\d+\s*(am|pm)", low):  # hours
        return True
    return False


# ---------------------------------------------------------------------------
# ABV
# ---------------------------------------------------------------------------
_ABV_PATTERNS = [
    re.compile(r"(\d{1,2}(?:\.\d{1,2})?)\s*%\s*(?:abv|alc(?:ohol)?(?:/vol)?|a\.b\.v\.?)", re.I),
    re.compile(r"abv[:\s]*(\d{1,2}(?:\.\d{1,2})?)\s*%?", re.I),
    re.compile(r"(\d{1,2}(?:\.\d{1,2})?)\s*abv", re.I),
]
_BARE_PCT = re.compile(r"^\s*(\d{1,2}(?:\.\d{1,2})?)\s*%\s*$")


def extract_abv(text: str | None, *, allow_bare: bool = False) -> float | None:
    """Return ABV as a float or None. ABV is optional; never fabricate one.

    Only matches explicit 'ABV' markers, or a bare '6.5%' when the caller is
    looking at a dedicated ABV element (allow_bare=True). Marketing copy such as
    '10% of proceeds' is ignored.
    """
    if not text:
        return None
    for pat in _ABV_PATTERNS:
        m = pat.search(text)
        if m:
            return _valid_abv(m.group(1))
    if allow_bare:
        m = _BARE_PCT.match(text)
        if m:
            return _valid_abv(m.group(1))
    return None


def _valid_abv(raw: str) -> float | None:
    try:
        v = float(raw)
    except ValueError:
        return None
    return round(v, 1) if 0.4 <= v <= 20 else None


# ---------------------------------------------------------------------------
# Style classification
# ---------------------------------------------------------------------------
STYLE_TAGS = [
    "WCIPA", "Hazy", "Hoppy", "Pilsner / Lager", "Light & Crispy", "Sour / Wild",
    "Stout / Dark", "Dark & Heavy", "Dark & Malty", "Other / Specialty",
]

_HOP_NAMES = r"citra|mosaic|nelson|simcoe|galaxy|el dorado|strata|azacca|amarillo|centennial|cascade|idaho 7|motueka|nectaron|sabro|talus|cryo"


def classify_beer(name: str | None, raw_style: str | None = None, abv: float | None = None) -> tuple[str, list[str]]:
    """Return (primary_style, style_tags). Tags overlap on purpose, for filter pills."""
    text = f"{name or ''} {raw_style or ''}".lower()
    style = (raw_style or "").lower()
    tags: list[str] = []

    def has(pattern: str, hay: str = text) -> bool:
        return re.search(pattern, hay) is not None

    hazy = has(r"\bhazy\b|\bneipa\b|new england|juicy|\bnepa\b|milkshake ipa|hazy ipa|brut ipa.*hazy|glitter")
    sour = has(r"\bsour\b|\bgose\b|\bberliner\b|\bwild\b|\bbrett|lambic|\bgueuze\b|flanders|\bfarmhouse\b|\bsaison\b|fruited kettle|\bkettle sour\b")
    pils = has(r"pilsner|\bpils\b|\blager\b|helles|kolsch|k[öo]lsch|dunkel lager|märzen|marzen|vienna|kellerbier|zwickel|czech|\bcream ale\b")
    stout = has(r"\bstout\b|\bporter\b|imperial stout|pastry stout|milk stout|oatmeal stout|schwarz")
    wcipa = has(r"west coast|\bwcipa\b|\bwc ipa\b|\bwc\b|dank|resin")
    ipa = has(r"\bipa\b|india pale|\bdipa\b|\btipa\b|double ipa|imperial ipa|pale ale|\bapa\b|hop[- ]?forward|session ipa|brut ipa")
    hops = has(_HOP_NAMES)
    malty = has(r"brown ale|amber|red ale|scotch ale|wee heavy|bock|doppelbock|dubbel|quad|tripel.*dark|old ale|barleywine.*english|irish red|\bmild\b")
    heavy = has(r"imperial|barrel[- ]aged|\bbarleywine\b|barley wine|\bbba\b|\bbourbon\b|pastry|wee heavy|quad")
    crisp = has(r"blonde|golden ale|lite|light lager|\bwheat\b|hefeweizen|witbier|\bwit\b|kolsch|k[öo]lsch|cream ale|session|\bamerican lager\b|mexican lager|\bcerveza\b|\bpilsner\b|\bhelles\b")

    if hazy:
        tags.append("Hazy")
    ipa_strict = has(r"\bipa\b|india pale|\bdipa\b|\btipa\b|double ipa|imperial ipa")
    if wcipa or (ipa_strict and not hazy and not sour):
        tags.append("WCIPA")
    if ipa or hops or hazy:
        tags.append("Hoppy")
    if pils:
        tags.append("Pilsner / Lager")
    if crisp and not stout and not ipa:
        tags.append("Light & Crispy")
    if sour:
        tags.append("Sour / Wild")
    if stout:
        tags.append("Stout / Dark")
    if stout and (heavy or (abv or 0) >= 8.0):
        tags.append("Dark & Heavy")
    elif malty:
        tags.append("Dark & Malty")
    elif heavy and not ipa and not stout:
        tags.append("Dark & Heavy")

    if not tags:
        tags.append("Other / Specialty")

    # de-dupe, keep order
    seen: set[str] = set()
    tags = [t for t in tags if not (t in seen or seen.add(t))]

    # Primary style priority
    for p in ("Sour / Wild", "Stout / Dark", "Hazy", "WCIPA", "Pilsner / Lager", "Dark & Malty",
              "Light & Crispy", "Hoppy", "Dark & Heavy", "Other / Specialty"):
        if p in tags:
            primary = p
            break
    else:
        primary = "Other / Specialty"
    return primary, tags


def normalize_name(s: str) -> str:
    """Stable key for matching a beer across runs."""
    s = clean_text(s).lower()
    s = re.sub(r"^\d+\s*[.)-]\s*", "", s)  # leading tap numbers
    s = re.sub(r"[^a-z0-9]+", " ", s)
    return s.strip()
