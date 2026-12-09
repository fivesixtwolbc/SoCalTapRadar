"""Scrape all venues and write docs/data/taplist.json.

Usage:
    python -m scraper.run                      # all enabled venues
    python -m scraper.run --only lb-example    # one or more venue ids
    python -m scraper.run --dry-run            # print summary, don't write
"""
from __future__ import annotations

import argparse
import json
import logging
import sys
from datetime import datetime, timezone
from pathlib import Path

from .adapters import ADAPTERS, FetchError, close_browser, fetch_html
from .normalizer import classify_beer, normalize_name

ROOT = Path(__file__).resolve().parent.parent
VENUES_PATH = ROOT / "scraper" / "venues.json"
OUT_PATH = ROOT / "docs" / "data" / "taplist.json"
SCHEMA_VERSION = 1
NEW_WINDOW_HOURS = 72  # frontend reads this to decide what counts as "Newly Tapped"

log = logging.getLogger("tap-radar")

VENUE_META_KEYS = (
    "id", "name", "branch", "region", "lat", "lng", "dog_friendly", "has_food",
    "is_taproom_only", "maps_url", "source_type", "url",
)


def now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def load_json(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return default


def tap_key(tap: dict) -> str:
    return normalize_name(tap["beer"])


def scrape_venue(venue: dict) -> list[dict]:
    """Fetch + parse + classify one venue. Raises FetchError on fetch problems."""
    adapter = ADAPTERS.get(venue["source_type"])
    if adapter is None:
        raise FetchError(f"unknown source_type {venue['source_type']!r}")
    html = fetch_html(
        venue["url"],
        render_js=bool(venue.get("render_js")),
        wait_selector=venue.get("wait_selector"),
    )
    items = adapter(html, venue)
    taps = []
    for it in items:
        style, tags = classify_beer(it.beer, it.raw_style, it.abv)
        it.normalized_style, it.style_tags = style, tags
        taps.append(it.to_dict())
    return taps


def merge_first_seen(new_taps: list[dict], prev_taps: list[dict], ts: str) -> list[dict]:
    """Carry first_seen across runs per (venue, beer); new beers get `ts`."""
    prev = {tap_key(t): t for t in prev_taps}
    for t in new_taps:
        old = prev.get(tap_key(t))
        t["first_seen"] = (old or {}).get("first_seen") or ts
        t["last_seen"] = ts
    return new_taps


def build_venue_record(venue: dict, prev: dict | None, ts: str) -> dict:
    prev = prev or {}
    prev_taps = prev.get("taps", [])
    record = {k: venue.get(k) for k in VENUE_META_KEYS}
    record["taps"] = []
    record["status"] = "ok"
    record["error"] = None
    record["last_success"] = prev.get("last_success")
    record["last_attempt"] = ts

    try:
        taps = scrape_venue(venue)
    except FetchError as exc:
        log.warning("%s: fetch error: %s", venue["id"], exc)
        record.update(taps=prev_taps, status="stale_error", error=str(exc)[:300])
        return record
    except Exception as exc:  # parser bug on one venue must not kill the run
        log.exception("%s: parser crashed", venue["id"])
        record.update(taps=prev_taps, status="stale_error", error=f"parser: {exc}"[:300])
        return record

    if not taps:
        # Empty parse: keep the last good taps instead of wiping the venue.
        log.warning("%s: parsed 0 taps; keeping %d cached", venue["id"], len(prev_taps))
        record.update(taps=prev_taps, status="stale_empty" if prev_taps else "empty")
        return record

    record["taps"] = merge_first_seen(taps, prev_taps, ts)
    record["last_success"] = ts
    return record


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", nargs="*", help="venue ids to scrape (others are carried over)")
    ap.add_argument("--venues", type=Path, default=VENUES_PATH)
    ap.add_argument("--out", type=Path, default=OUT_PATH)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("-v", "--verbose", action="store_true")
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.DEBUG if args.verbose else logging.INFO, format="%(levelname)s %(message)s")

    venues = load_json(args.venues, [])
    previous = load_json(args.out, {})
    prev_by_id = {v["id"]: v for v in previous.get("venues", [])}
    ts = now_iso()

    records = []
    try:
        for v in venues:
            if not v.get("enabled", True):
                continue
            if args.only and v["id"] not in args.only:
                if v["id"] in prev_by_id:
                    records.append(prev_by_id[v["id"]])
                continue
            log.info("scraping %s", v["id"])
            records.append(build_venue_record(v, prev_by_id.get(v["id"]), ts))
    finally:
        close_browser()

    out = {
        "schema_version": SCHEMA_VERSION,
        "generated_at": ts,
        "new_window_hours": NEW_WINDOW_HOURS,
        "venues": records,
    }

    ok = sum(1 for r in records if r["status"] == "ok")
    taps = sum(len(r["taps"]) for r in records)
    log.info("done: %d/%d venues ok, %d taps total", ok, len(records), taps)
    for r in records:
        if r["status"] != "ok":
            log.warning("  %-28s %s %s", r["id"], r["status"], r.get("error") or "")

    if args.dry_run:
        return 0
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    # Exit 0 even with stale venues: the workflow should still commit cached data.
    # Fail only if EVERY venue failed, which usually means a network/config problem.
    return 1 if records and ok == 0 and not args.only else 0


if __name__ == "__main__":
    sys.exit(main())
