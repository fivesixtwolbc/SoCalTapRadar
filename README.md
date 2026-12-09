# SoCal Tap Radar

Mobile-first iOS PWA + Python scraper that pools current tap lists for breweries, taprooms and beer bars
across Long Beach, OC, LA, SD and SLO. Static frontend in `docs/` (GitHub Pages), data in
`docs/data/taplist.json`, refreshed by GitHub Actions.

```
docs/                 static site: index.html, style.css, app.js, manifest.json, sw.js, icons/, data/taplist.json
scraper/              run.py (orchestrator), normalizer.py, validate.py, venues.json, adapters/, schema/
tests/                pytest + HTML fixtures
scripts/              make_icons.py, make_demo_data.py
.github/workflows/    scrape.yml (cron + manual), test.yml (PRs)
```

The frontend and scraper only talk through `docs/data/taplist.json` (schema: `scraper/schema/taplist.schema.json`).

## Setup
1. Create a GitHub repo `socal-tap-radar`, push this folder to `main`.
2. **Settings → Pages**: Source = *Deploy from a branch*, Branch = `main`, Folder = `/docs`.
3. **Settings → Actions → General → Workflow permissions**: *Read and write permissions* (the scrape job commits the JSON).
4. Open `https://<you>.github.io/socal-tap-radar/` on your iPhone, Share → *Add to Home Screen*.

The repo ships with **fictional demo data** so the UI works immediately. The first real scrape overwrites it.

## Add venues
Edit `scraper/venues.json` (copy an `example-*` entry, set `"enabled": true`, fill in a real taplist URL).
`source_type`: `untappd` | `taphunter` | `custom_html`. Optional: `render_js`, `wait_selector`, `selector`
(CSS selector for one beer entry), `item_selector` (TapHunter). Point at the actual taplist page, not the homepage.

## Run locally
```
pip install -r requirements.txt && playwright install chromium
python -m pytest -q
python -m scraper.run --only my-venue-id -v     # scrape one venue
python -m scraper.validate
python -m http.server 8000 --directory docs     # then open http://localhost:8000
```

## Verify a deploy
- **Actions → Scrape tap lists → Run workflow** (optionally enter venue ids). Log ends with `done: N/M venues ok, T taps total`; any venue not `ok` is listed with its reason.
- `docs/data/taplist.json`: each venue has `status` (`ok`, `stale_empty`, `stale_error`, `empty`), `last_success`, and taps with a stable `first_seen`.
- PWA: stale venues show an amber "Last good scrape …" badge; "Newly Tapped" shows beers first seen within `new_window_hours` (a venue's very first scrape is never marked new).

## Data rules
- ABV is optional (`null`); it is only parsed from explicit ABV markers, never from stray `%` text.
- A failed or empty scrape keeps the previous taps (`stale_error` / `stale_empty`) instead of wiping the venue.
- `first_seen` is keyed on `(venue_id, normalized beer name)`.
