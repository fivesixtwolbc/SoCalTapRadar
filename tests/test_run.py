import json

from scraper import run
from scraper.adapters.base import FetchError

VENUE = {
    "id": "v1", "name": "V1", "region": "OC", "lat": 33.0, "lng": -117.0,
    "source_type": "custom_html", "url": "https://example.invalid/tap",
}


def tap(name, first_seen="2026-01-01T00:00:00Z"):
    return {"beer": name, "first_seen": first_seen, "is_guest": False, "abv": None,
            "normalized_style": "Other / Specialty", "style_tags": ["Other / Specialty"]}


def test_first_seen_preserved_and_new_stamped(monkeypatch):
    monkeypatch.setattr(run, "scrape_venue", lambda v: [tap("Old Beer", "x"), tap("New Beer", "x")])
    prev = {"taps": [tap("Old Beer", "2026-01-01T00:00:00Z")], "last_success": "2026-01-01T00:00:00Z"}
    rec = run.build_venue_record(VENUE, prev, "2026-02-02T00:00:00Z")
    by = {t["beer"]: t for t in rec["taps"]}
    assert by["Old Beer"]["first_seen"] == "2026-01-01T00:00:00Z"
    assert by["New Beer"]["first_seen"] == "2026-02-02T00:00:00Z"
    assert rec["status"] == "ok" and rec["last_success"] == "2026-02-02T00:00:00Z"


def test_stale_error_keeps_cached(monkeypatch):
    def boom(v):
        raise FetchError("HTTPError: 503")
    monkeypatch.setattr(run, "scrape_venue", boom)
    prev = {"taps": [tap("Cached")], "last_success": "2026-01-01T00:00:00Z"}
    rec = run.build_venue_record(VENUE, prev, "2026-02-02T00:00:00Z")
    assert rec["status"] == "stale_error"
    assert [t["beer"] for t in rec["taps"]] == ["Cached"]
    assert rec["last_success"] == "2026-01-01T00:00:00Z"
    assert "503" in rec["error"]


def test_stale_empty_keeps_cached(monkeypatch):
    monkeypatch.setattr(run, "scrape_venue", lambda v: [])
    prev = {"taps": [tap("Cached")]}
    rec = run.build_venue_record(VENUE, prev, "2026-02-02T00:00:00Z")
    assert rec["status"] == "stale_empty"
    assert len(rec["taps"]) == 1


def test_empty_with_no_cache(monkeypatch):
    monkeypatch.setattr(run, "scrape_venue", lambda v: [])
    rec = run.build_venue_record(VENUE, None, "2026-02-02T00:00:00Z")
    assert rec["status"] == "empty" and rec["taps"] == []


def test_parser_crash_is_contained(monkeypatch):
    def boom(v):
        raise ValueError("bad selector")
    monkeypatch.setattr(run, "scrape_venue", boom)
    rec = run.build_venue_record(VENUE, {"taps": [tap("Cached")]}, "2026-02-02T00:00:00Z")
    assert rec["status"] == "stale_error" and len(rec["taps"]) == 1


def test_end_to_end_writes_valid_schema(monkeypatch, tmp_path):
    from scraper.validate import validate
    venues = tmp_path / "venues.json"
    venues.write_text(json.dumps([VENUE]))
    out = tmp_path / "taplist.json"
    monkeypatch.setattr(run, "scrape_venue", lambda v: [
        {"beer": "Sunny Haze", "brewery": "V1", "is_guest": False, "raw_style": "Hazy IPA",
         "normalized_style": "Hazy", "style_tags": ["Hazy", "Hoppy"], "abv": 6.5,
         "first_seen": None, "last_seen": None, "notes": None}])
    assert run.main(["--venues", str(venues), "--out", str(out)]) == 0
    assert validate(out) == []
    data = json.loads(out.read_text())
    assert data["venues"][0]["taps"][0]["first_seen"]
