from datetime import date

import pytest

from kalkihawa import cpcb_pdf
from kalkihawa.cpcb_pdf import NotAPdfError, bulletin_url, download_pdf, parse_city

# Text layout copied from the real CPCB bulletin of 22 Dec 2026 (as extracted by pypdf).
SAMPLE = """Air Quality Index on Dec 22, 2026 @ 4 PM
(Average of past 24 hours)
S.No City Air Quality Index Value Prominent Pollutant No. of Stations
119 Jabalpur Moderate 133 PM2.5 2/2
120 Jaipur Moderate 153 PM2.5, PM10 7/7
Jaisalmer Satisfactory 78 PM10 1/1
83 Delhi Very Poor 323 PM2.5 56/59
185 Mumbai Moderate 143 PM2.5 21/26
Navi Mumbai Moderate 160 PM10 5/6
Machilipatnam Satisfactory 66 PM10 1/1
217 Patna Poor 232 PM2.5 6/6
"""


def test_parses_jaipur_row():
    assert parse_city(SAMPLE, "Jaipur") == {
        "date": date(2026, 12, 22),
        "aqi": 153,
        "aqi_category": "Moderate",
        "prominent_pollutant": "PM2.5, PM10",
        "stations_participated": 7,
        "stations_total": 7,
    }


def test_two_word_category():
    row = parse_city(SAMPLE, "Delhi")
    assert row["aqi_category"] == "Very Poor"
    assert row["aqi"] == 323


@pytest.mark.parametrize("city, aqi", [("Mumbai", 143), ("Navi Mumbai", 160), ("Patna", 232),
                                       ("Jaisalmer", 78), ("Machilipatnam", 66)])
def test_similar_city_names_are_not_confused(city, aqi):
    assert parse_city(SAMPLE, city)["aqi"] == aqi


def test_missing_city_raises():
    with pytest.raises(ValueError, match="Kota not found"):
        parse_city(SAMPLE, "Kota")


def test_missing_header_raises():
    with pytest.raises(ValueError, match="header"):
        parse_city("120 Jaipur Moderate 153 PM2.5 7/7", "Jaipur")


def test_url_template_is_configurable():
    url = bulletin_url(date(2026, 12, 3), "https://example.org/b/{yyyymmdd}.pdf")
    assert url == "https://example.org/b/20261203.pdf"


class FakeResponse:
    def __init__(self, content, content_type):
        self.content = content
        self.headers = {"content-type": content_type}

    def raise_for_status(self):
        pass


def test_html_instead_of_pdf_fails_clearly(monkeypatch, tmp_path):
    html = b"<!DOCTYPE html><html><title>Home | CPCB</title></html>"
    monkeypatch.setattr(cpcb_pdf.http_client, "get", lambda *a, **k: FakeResponse(html, "text/html; charset=utf-8"))
    with pytest.raises(NotAPdfError, match="got an HTML page.*CPCB_BULLETIN_URL"):
        download_pdf(date(2026, 12, 22), folder=tmp_path, template="https://example.org/{yyyymmdd}.pdf")
    assert list(tmp_path.iterdir()) == []  # nothing saved


def test_real_pdf_is_saved(monkeypatch, tmp_path):
    monkeypatch.setattr(cpcb_pdf.http_client, "get", lambda *a, **k: FakeResponse(b"%PDF-1.7 fake", "application/pdf"))
    path = download_pdf(date(2026, 12, 22), folder=tmp_path, template="https://example.org/{yyyymmdd}.pdf")
    assert path.name == "AQI_Bulletin_20261222.pdf"
    assert path.read_bytes() == b"%PDF-1.7 fake"
