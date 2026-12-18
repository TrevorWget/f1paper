from f1paper.config import (
    AppConfig,
    DriverConfig,
    TeamConfig,
    default_config_dir,
    default_config_path,
    ensure_config_exists,
    load_config,
    save_config,
)


def test_parsed_resolution_auto_and_explicit():
    assert AppConfig(resolution="auto").parsed_resolution() is None
    assert AppConfig(resolution="2560x1440").parsed_resolution() == (2560, 1440)
    assert AppConfig(resolution="1920X1080").parsed_resolution() == (1920, 1080)


def test_load_missing_file_returns_defaults(tmp_path):
    config = load_config(tmp_path / "missing.yaml")

    assert config.resolution == "auto"
    assert config.history_size == 30
    assert config.sources["reddit"] is True
    assert "ferrari" in config.teams
    assert config.drivers == {}


def test_save_and_load_round_trip(tmp_path):
    path = tmp_path / "config.yaml"
    config = AppConfig(
        resolution="1920x1080",
        history_size=5,
        off_week_buffer_days=2,
        min_resolution_required=False,
        reddit_include_untagged=True,
        sources={
            "f1_official": True,
            "reddit": False,
            "twitter": True,
            "instagram": False,
        },
        teams={"ferrari": TeamConfig(enabled=False, weight=200)},
        drivers={"leclerc": DriverConfig(enabled=True, weight=50, team="ferrari")},
    )

    save_config(config, path)
    loaded = load_config(path)

    assert loaded.resolution == "1920x1080"
    assert loaded.history_size == 5
    assert loaded.off_week_buffer_days == 2
    assert loaded.min_resolution_required is False
    assert loaded.reddit_include_untagged is True
    assert loaded.sources["reddit"] is False
    assert loaded.sources["f1_official"] is True
    assert loaded.teams["ferrari"].enabled is False
    assert loaded.teams["ferrari"].weight == 200
    assert loaded.drivers["leclerc"].weight == 50
    assert loaded.drivers["leclerc"].team == "ferrari"


def test_config_dir_follows_environment_override(monkeypatch, tmp_path):
    monkeypatch.setenv("F1PAPER_CONFIG_DIR", str(tmp_path))

    assert default_config_dir() == tmp_path
    assert default_config_path() == tmp_path / "config.yaml"


def test_ensure_config_exists_writes_defaults_once(tmp_path):
    path = tmp_path / "config.yaml"

    ensure_config_exists(path)
    loaded = load_config(path)
    assert loaded.resolution == "auto"

    loaded.resolution = "800x600"
    save_config(loaded, path)
    ensure_config_exists(path)

    assert load_config(path).resolution == "800x600"
