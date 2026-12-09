from pathlib import Path

from scraper.adapters import custom_html, taphunter, untappd

FIX = Path(__file__).parent / "fixtures"


def read(name):
    return (FIX / name).read_text(encoding="utf-8")


def by_name(items):
    return {i.beer: i for i in items}


def test_untappd():
    venue = {"id": "x", "name": "Example Brewing", "brewery": "Example Brewing"}
    items = by_name(untappd.parse(read("untappd.html"), venue))
    assert set(items) == {"Sunny Haze", "Coast Pils", "Midnight Oil"}  # no gift card, no wine
    assert items["Sunny Haze"].abv == 6.5
    assert items["Sunny Haze"].brewery == "Example Brewing"
    assert not items["Sunny Haze"].is_guest
    assert items["Coast Pils"].is_guest
    assert items["Midnight Oil"].abv is None  # ABV optional, beer kept


def test_taphunter():
    venue = {"id": "x", "name": "Home Base Brewing", "brewery": "Home Base Brewing"}
    items = by_name(taphunter.parse(read("taphunter.html"), venue))
    assert set(items) == {"Nelson Fog", "Guest Gose", "No ABV Amber"}
    assert items["Guest Gose"].is_guest
    assert not items["Nelson Fog"].is_guest
    assert items["No ABV Amber"].abv is None


def test_custom_selector_block():
    venue = {"id": "x", "name": "Dank Place", "selector": ".beer-card"}
    items = by_name(custom_html.parse(read("custom.html"), venue))
    assert "Dank Memory" in items and items["Dank Memory"].abv == 7.2
    assert items["Lunch Lager"].brewery == "Other Brewing"
    assert items["Lunch Lager"].is_guest
    assert "Logo T-Shirt" not in items
    # Charity "10%" copy must never become a beer or an ABV
    assert all(i.abv != 10.0 for i in items.values())


def test_custom_heading_fallback():
    venue = {"id": "x", "name": "Heading Place"}
    items = by_name(custom_html.parse(read("custom_headings.html"), venue))
    assert items["Citra Slam"].abv == 8.5
    assert "Plain Brown" in items and items["Plain Brown"].abv is None
    assert "Visit Us" not in items and "On Tap" not in items
