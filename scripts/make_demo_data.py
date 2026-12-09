"""Write DEMO data to docs/data/taplist.json so the PWA works before the first real scrape.
All venues and beers here are fictional. The first real scraper run overwrites this file."""
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from scraper.normalizer import classify_beer

ROOT = Path(__file__).resolve().parent.parent
now = datetime.now(timezone.utc).replace(microsecond=0)
iso = lambda d: d.isoformat().replace("+00:00", "Z")
old, recent = iso(now - timedelta(days=20)), iso(now - timedelta(hours=10))

def tap(beer, brewery, style, abv, guest=False, first=old):
    s, tags = classify_beer(beer, style, abv)
    return {"beer": beer, "brewery": brewery, "is_guest": guest, "raw_style": style, "normalized_style": s,
            "style_tags": tags, "abv": abv, "first_seen": first, "last_seen": iso(now), "notes": None}

def venue(id, name, region, lat, lng, taps, branch=None, dog=True, food=False, only=False, status="ok", err=None):
    return {"id": id, "name": name, "branch": branch, "region": region, "lat": lat, "lng": lng,
            "dog_friendly": dog, "has_food": food, "is_taproom_only": only, "maps_url": None,
            "source_type": "custom_html", "url": "https://example.invalid/taplist", "status": status,
            "error": err, "last_success": iso(now - timedelta(days=(2 if status != "ok" else 0))),
            "last_attempt": iso(now), "taps": taps}

venues = [
  venue("demo-lb-harbor", "Demo Harbor Taproom", "Long Beach", 33.7701, -118.1937, [
    tap("Sunny Haze", "Demo Harbor", "Hazy IPA", 6.5, first=recent),
    tap("Dank Memory", "Demo Harbor", "West Coast IPA", 7.2),
    tap("Coast Pils", "Demo Harbor", "Czech Pilsner", 4.9),
    tap("Midnight Oil", "Demo Harbor", "Imperial Stout", 10.5),
    tap("Guest Gose", "Faraway Brewing", "Gose", None, guest=True, first=recent)], food=False, only=True),
  venue("demo-oc-bar", "Demo Beer Bar", "OC", 33.6595, -117.9988, [
    tap("Citra Slam", "Example Co", "Double IPA", 8.5, guest=True),
    tap("Tart Cherry", "Sample Sours", "Fruited Sour", 5.0, guest=True),
    tap("Lunch Lager", "Other Brewing", "Helles Lager", 4.8, guest=True),
    tap("No ABV Amber", "Other Brewing", "Amber Ale", None, guest=True)], branch="Costa Mesa", dog=False, food=True),
  venue("demo-sd-stale", "Demo Stale Brewing", "SD", 32.7157, -117.1611, [
    tap("Cached Pale", "Demo Stale", "American Pale Ale", 5.6)], status="stale_error", err="HTTPError: 503"),
  venue("demo-slo", "Demo Central Coast Ales", "SLO", 35.2828, -120.6596, [
    tap("Oak Porter", "Demo CC", "Porter", 6.0), tap("Wheat Wave", "Demo CC", "Hefeweizen", 5.1)], food=True),
]
out = {"schema_version": 1, "generated_at": iso(now), "new_window_hours": 72, "venues": venues}
path = ROOT / "docs" / "data" / "taplist.json"
path.parent.mkdir(parents=True, exist_ok=True)
path.write_text(json.dumps(out, indent=2) + "\n")
print("wrote", path)
