import ctypes
import subprocess
import types

import pytest

from f1paper.wallpaper import WallpaperError, set_wallpaper
import f1paper.wallpaper as wallpaper


def test_set_wallpaper_missing_file(tmp_path):
    with pytest.raises(WallpaperError, match="does not exist"):
        set_wallpaper(tmp_path / "missing.jpg")


def test_set_wallpaper_linux_gnome_calls_gsettings(tmp_path, monkeypatch):
    image = tmp_path / "wall.jpg"
    image.write_bytes(b"jpeg-bytes")
    calls = []

    monkeypatch.setattr(wallpaper.platform, "system", lambda: "Linux")
    monkeypatch.setenv("XDG_CURRENT_DESKTOP", "ubuntu:GNOME")

    def fake_run(cmd, check=False):
        calls.append((list(cmd), check))
        return subprocess.CompletedProcess(cmd, 0)

    monkeypatch.setattr(wallpaper.subprocess, "run", fake_run)

    set_wallpaper(image)

    assert calls[0][0][:4] == ["gsettings", "set", "org.gnome.desktop.background", "picture-uri"]
    assert calls[0][0][-1] == image.resolve().as_uri()
    assert calls[0][1] is True
    assert any(cmd[-2] == "picture-uri-dark" for cmd, _check in calls)


def test_set_wallpaper_linux_without_desktop_tools_raises(tmp_path, monkeypatch):
    image = tmp_path / "wall.jpg"
    image.write_bytes(b"jpeg-bytes")

    monkeypatch.setattr(wallpaper.platform, "system", lambda: "Linux")
    monkeypatch.delenv("XDG_CURRENT_DESKTOP", raising=False)

    def fake_run(cmd, check=False):
        assert cmd[0] == "feh"
        raise FileNotFoundError("feh")

    monkeypatch.setattr(wallpaper.subprocess, "run", fake_run)

    with pytest.raises(WallpaperError, match="feh"):
        set_wallpaper(image)


def test_set_wallpaper_windows_uses_system_parameters(tmp_path, monkeypatch):
    image = tmp_path / "wall.jpg"
    image.write_bytes(b"jpeg-bytes")
    seen = {}

    class User32:
        def SystemParametersInfoW(self, action, ui_param, path, flags):
            seen["args"] = (action, ui_param, path, flags)
            return 1

    monkeypatch.setattr(wallpaper.platform, "system", lambda: "Windows")
    # Linux CPython has no ctypes.windll; the Windows setter imports ctypes and uses it.
    monkeypatch.setattr(ctypes, "windll", types.SimpleNamespace(user32=User32()), raising=False)

    set_wallpaper(image)

    assert seen["args"][0] == 20
    assert seen["args"][2] == str(image)


def test_set_wallpaper_rejects_unsupported_platform(tmp_path, monkeypatch):
    image = tmp_path / "wall.jpg"
    image.write_bytes(b"jpeg-bytes")
    monkeypatch.setattr(wallpaper.platform, "system", lambda: "Darwin")

    with pytest.raises(WallpaperError, match="Unsupported platform"):
        set_wallpaper(image)
