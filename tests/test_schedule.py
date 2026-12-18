from datetime import datetime, timedelta, timezone

import f1paper.schedule as schedule
from f1paper.schedule import (
    JOLPICA_BASE,
    Roster,
    build_weekend_from_race_dict,
    fetch_roster,
    get_active_weekend,
    get_most_recent_weekend,
    is_active,
    match_roster_in_text,
)

SAMPLE_RACE = {
    "season": "2026",
    "round": "5",
    "raceName": "Miami Grand Prix",
    "Circuit": {
        "circuitName": "Miami International Autodrome",
        "Location": {"country": "USA"},
    },
    "date": "2026-05-03",
    "time": "20:00:00Z",
    "FirstPractice": {"date": "2026-05-01", "time": "16:30:00Z"},
    "SecondPractice": {"date": "2026-05-01", "time": "20:00:00Z"},
    "Qualifying": {"date": "2026-05-02", "time": "20:00:00Z"},
}


def test_build_weekend_from_race_dict_window():
    weekend = build_weekend_from_race_dict(SAMPLE_RACE, buffer_days=1)

    assert weekend.race_name == "Miami Grand Prix"
    assert weekend.season == "2026"
    # window starts at the earliest session (FirstPractice)
    assert weekend.window_start == datetime(2026, 5, 1, 16, 30, tzinfo=timezone.utc)
    # window ends race day + 1 day buffer
    assert weekend.window_end == datetime(2026, 5, 4, 20, 0, tzinfo=timezone.utc)


def test_is_active_inside_and_outside_window():
    weekend = build_weekend_from_race_dict(SAMPLE_RACE, buffer_days=1)

    during = datetime(2026, 5, 2, 12, 0, tzinfo=timezone.utc)
    before = weekend.window_start - timedelta(days=2)
    after = weekend.window_end + timedelta(days=2)

    assert is_active(weekend, during) is True
    assert is_active(weekend, before) is False
    assert is_active(weekend, after) is False


def test_build_weekend_handles_missing_session_data():
    minimal = {
        "season": "2026",
        "round": "1",
        "raceName": "Australian Grand Prix",
        "Circuit": {"circuitName": "Albert Park", "Location": {"country": "Australia"}},
        "date": "2026-03-08",
        "time": "05:00:00Z",
    }
    weekend = build_weekend_from_race_dict(minimal, buffer_days=1)
    assert weekend.window_start == datetime(2026, 3, 8, 5, 0, tzinfo=timezone.utc)
    assert weekend.window_end == datetime(2026, 3, 9, 5, 0, tzinfo=timezone.utc)


def test_match_roster_in_text_finds_team_and_driver_and_infers_team():
    roster = Roster(
        constructors={"mercedes": "Mercedes", "ferrari": "Ferrari"},
        drivers={
            "hamilton": {"name": "Lewis Hamilton", "team": "ferrari"},
            "russell": {"name": "George Russell", "team": "mercedes"},
        },
    )

    teams, drivers = match_roster_in_text(
        "Lewis Hamilton (GBR) Ferrari at the Miami Grand Prix", roster
    )

    assert drivers == ["hamilton"]
    assert "ferrari" in teams


def test_match_roster_in_text_no_match():
    roster = Roster(constructors={"mercedes": "Mercedes"}, drivers={})
    teams, drivers = match_roster_in_text("A general paddock photo", roster)
    assert teams == []
    assert drivers == []


EARLIER_RACE = {
    "season": "2026",
    "round": "1",
    "raceName": "Australian Grand Prix",
    "Circuit": {"circuitName": "Albert Park", "Location": {"country": "Australia"}},
    "date": "2026-03-08",
    "time": "05:00:00Z",
}


class _JsonResponse:
    def __init__(self, payload):
        self.payload = payload

    def raise_for_status(self):
        return None

    def json(self):
        return self.payload


def _mock_get(monkeypatch, routes):
    def fake_get(url, params=None, headers=None, timeout=None):
        assert headers and headers.get("User-Agent")
        assert timeout == 20
        if url not in routes:
            raise AssertionError(f"unexpected URL {url}")
        expected_params, payload = routes[url]
        assert params == expected_params
        return _JsonResponse(payload)

    monkeypatch.setattr(schedule.requests, "get", fake_get)


def test_get_active_and_recent_weekends_use_mocked_calendar(monkeypatch):
    payload = {"MRData": {"RaceTable": {"Races": [EARLIER_RACE, SAMPLE_RACE]}}}
    _mock_get(monkeypatch, {f"{JOLPICA_BASE}/current.json": (None, payload)})

    during_miami = datetime(2026, 5, 2, 12, 0, tzinfo=timezone.utc)
    active = get_active_weekend(during_miami, buffer_days=1)
    recent = get_most_recent_weekend(during_miami, buffer_days=1)

    assert active is not None and active.race_name == "Miami Grand Prix"
    # Miami's race session is still in the future, so the most recent completed race is Australia.
    assert recent is not None and recent.race_name == "Australian Grand Prix"

    off_season = datetime(2026, 1, 1, tzinfo=timezone.utc)
    assert get_active_weekend(off_season, buffer_days=1) is None
    assert get_most_recent_weekend(off_season, buffer_days=1) is None


def test_fetch_roster_maps_constructor_ids_and_caches(tmp_path, monkeypatch):
    payload = {
        "MRData": {
            "StandingsTable": {
                "StandingsLists": [
                    {
                        "DriverStandings": [
                            {
                                "Driver": {
                                    "driverId": "verstappen",
                                    "givenName": "Max",
                                    "familyName": "Verstappen",
                                },
                                "Constructors": [{"constructorId": "rb", "name": "Racing Bulls"}],
                            }
                        ]
                    }
                ]
            }
        }
    }
    _mock_get(
        monkeypatch,
        {f"{JOLPICA_BASE}/2026/driverStandings.json": ({"limit": 100}, payload)},
    )

    roster = fetch_roster("2026", cache_dir=tmp_path, max_age_seconds=0)

    assert roster.constructors["racing_bulls"] == "Racing Bulls"
    assert roster.drivers["verstappen"] == {"name": "Max Verstappen", "team": "racing_bulls"}
    assert (tmp_path / "roster_2026.json").exists()

    def fail_get(*args, **kwargs):
        raise AssertionError("fresh roster cache should skip the network")

    monkeypatch.setattr(schedule.requests, "get", fail_get)
    cached = fetch_roster("2026", cache_dir=tmp_path, max_age_seconds=3600)
    assert cached.drivers["verstappen"]["name"] == "Max Verstappen"
