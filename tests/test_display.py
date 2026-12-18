import sys
import types

from f1paper.cli import _detect_target_resolution
from f1paper.config import AppConfig


def _install_screeninfo(monkeypatch, get_monitors):
    monkeypatch.setitem(sys.modules, "screeninfo", types.SimpleNamespace(get_monitors=get_monitors))


def test_explicit_resolution_does_not_query_display(monkeypatch):
    def get_monitors():
        raise AssertionError("display hardware should not be queried")

    _install_screeninfo(monkeypatch, get_monitors)

    assert _detect_target_resolution(AppConfig(resolution="3440x1440"), None) == (3440, 1440)
    assert _detect_target_resolution(AppConfig(resolution="auto"), "1280x720") == (1280, 720)


def test_auto_resolution_uses_primary_monitor(monkeypatch):
    class Monitor:
        def __init__(self, width, height, is_primary):
            self.width = width
            self.height = height
            self.is_primary = is_primary

    _install_screeninfo(
        monkeypatch,
        lambda: [Monitor(800, 600, False), Monitor(2560, 1440, True)],
    )

    assert _detect_target_resolution(AppConfig(resolution="auto"), None) == (2560, 1440)


def test_auto_resolution_falls_back_when_display_query_fails(monkeypatch):
    def get_monitors():
        raise RuntimeError("no display")

    _install_screeninfo(monkeypatch, get_monitors)

    assert _detect_target_resolution(AppConfig(resolution="auto"), None) == (1920, 1080)
