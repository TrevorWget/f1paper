from datetime import datetime, timezone

import requests

from f1paper.config import AppConfig
from f1paper.schedule import RaceWeekend, Roster
from f1paper.sources import f1_official


WEEKEND = RaceWeekend(
    season="2026",
    round="5",
    race_name="Miami Grand Prix",
    circuit_name="Miami International Autodrome",
    country="USA",
    race_date=datetime(2026, 5, 3, 20, 0, tzinfo=timezone.utc),
    window_start=datetime(2026, 5, 1, 16, 30, tzinfo=timezone.utc),
    window_end=datetime(2026, 5, 4, 20, 0, tzinfo=timezone.utc),
)

ROSTER = Roster(
    constructors={"ferrari": "Ferrari", "mercedes": "Mercedes"},
    drivers={"hamilton": {"name": "Lewis Hamilton", "team": "ferrari"}},
)

LISTING_HTML = """
<html><body>
  <a href="/en/latest/article/race-report.html">Miami Grand Prix race report</a>
  <a href="/en/latest/article/miami-gallery.html">Miami Grand Prix gallery: best images</a>
</body></html>
"""

ARTICLE_HTML = """
<html><body>
  <figure>
    <img alt="short"
         src="https://cdn.example/fallback.jpg"
         srcset="https://cdn.example/small.jpg 640w, https://cdn.example/wide.jpg 1920w">
    <figcaption>Lewis Hamilton (GBR) Ferrari at the Miami Grand Prix</figcaption>
  </figure>
  <img alt="logo" src="https://cdn.example/logo.png">
</body></html>
"""


class _Response:
    def __init__(self, text: str):
        self.text = text

    def raise_for_status(self) -> None:
        return None


class _Session:
    def __init__(self, pages: dict[str, str]):
        self.pages = pages
        self.urls: list[str] = []

    def get(self, url, headers=None, timeout=None):
        self.urls.append(url)
        if url not in self.pages:
            raise requests.ConnectionError(url)
        return _Response(self.pages[url])


def test_fetch_parses_gallery_without_network(monkeypatch):
    article_url = "https://www.formula1.com/en/latest/article/miami-gallery.html"
    session = _Session(
        {
            "https://www.formula1.com/en/latest/all": LISTING_HTML,
            article_url: ARTICLE_HTML,
        }
    )
    monkeypatch.setattr(f1_official.requests, "Session", lambda: session)

    candidates = f1_official.fetch(WEEKEND, ROSTER, AppConfig())

    assert [c.url for c in candidates] == ["https://cdn.example/wide.jpg"]
    assert candidates[0].source == "f1_official"
    assert candidates[0].drivers == ["hamilton"]
    assert "ferrari" in candidates[0].teams
    assert article_url in session.urls


def test_fetch_returns_empty_when_listings_fail(monkeypatch):
    class Boom:
        def get(self, url, headers=None, timeout=None):
            raise requests.ConnectionError("offline")

    monkeypatch.setattr(f1_official.requests, "Session", lambda: Boom())

    assert f1_official.fetch(WEEKEND, ROSTER, AppConfig()) == []
