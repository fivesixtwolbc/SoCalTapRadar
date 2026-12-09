import pytest

from scraper.normalizer import classify_beer, extract_abv, is_noise_item, normalize_name


@pytest.mark.parametrize("text", [
    "Home", "Privacy Policy", "© 2026 Foo Brewing", "Order Online", "(562) 555-1234",
    "Open Mon-Fri 12pm - 9pm", "https://example.com", "x" * 200, "$12", "",
])
def test_noise_detected(text):
    assert is_noise_item(text)


@pytest.mark.parametrize("text", ["Sunny Haze", "Coast Pils", "Citra Slam DIPA"])
def test_real_beer_not_noise(text):
    assert not is_noise_item(text)


def test_abv_explicit_forms():
    assert extract_abv("6.5% ABV • 40 IBU") == 6.5
    assert extract_abv("ABV: 7.2%") == 7.2
    assert extract_abv("5 abv") == 5.0


def test_abv_ignores_marketing_percent():
    assert extract_abv("We donate 10% of proceeds to charity") is None
    assert extract_abv("20% off growlers") is None


def test_abv_bare_only_when_allowed():
    assert extract_abv("7.2%") is None
    assert extract_abv("7.2%", allow_bare=True) == 7.2


def test_abv_missing_is_none():
    assert extract_abv(None) is None
    assert extract_abv("Hazy IPA") is None


def test_abv_out_of_range_rejected():
    assert extract_abv("99% ABV") is None


@pytest.mark.parametrize("name,style,abv,primary,expected_tags", [
    ("Sunny Haze", "Hazy IPA", 6.5, "Hazy", {"Hazy", "Hoppy"}),
    ("Dank Memory", "West Coast IPA", 7.2, "WCIPA", {"WCIPA", "Hoppy"}),
    ("Coast Pils", "Czech Pilsner", 4.9, "Pilsner / Lager", {"Pilsner / Lager"}),
    ("Midnight Oil", "Imperial Stout", 10.0, "Stout / Dark", {"Stout / Dark", "Dark & Heavy"}),
    ("Tart Cherry", "Fruited Sour", 5.0, "Sour / Wild", {"Sour / Wild"}),
    ("No ABV Amber", "Amber Ale", None, "Dark & Malty", {"Dark & Malty"}),
    ("Mystery", None, None, "Other / Specialty", {"Other / Specialty"}),
])
def test_classify(name, style, abv, primary, expected_tags):
    p, tags = classify_beer(name, style, abv)
    assert p == primary
    assert expected_tags <= set(tags)


def test_normalize_name_strips_tap_numbers():
    assert normalize_name("12. Sunny  Haze!") == "sunny haze"


def test_plain_pale_ale_is_hoppy_not_wcipa():
    _, tags = classify_beer("Cached Pale", "American Pale Ale", 5.6)
    assert "Hoppy" in tags and "WCIPA" not in tags


def test_hazy_ipa_is_not_wcipa():
    _, tags = classify_beer("Sunny Haze", "Hazy IPA", 6.5)
    assert "WCIPA" not in tags
