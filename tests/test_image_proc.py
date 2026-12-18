from io import BytesIO
from pathlib import Path

import requests
from PIL import Image

from f1paper.image_proc import MAX_IMAGE_BYTES, crop_resize_cover, download_candidate
from f1paper.sources.base import Candidate


def _png_bytes(width: int, height: int, color: tuple[int, int, int]) -> bytes:
    buffer = BytesIO()
    Image.new("RGB", (width, height), color).save(buffer, format="PNG")
    return buffer.getvalue()


class _Response:
    def __init__(self, body: bytes, headers: dict | None = None, chunks: list[bytes] | None = None):
        self.content = body
        self.headers = headers or {}
        self._chunks = chunks if chunks is not None else [body]
        self.consumed = False

    def raise_for_status(self) -> None:
        return None

    def iter_content(self, chunk_size: int = 65536):
        self.consumed = True
        yield from self._chunks


def _candidate(url: str = "https://cdn.example/photo.png") -> Candidate:
    return Candidate(url=url, source="test", teams=["ferrari"])


def test_crop_resize_cover_uses_center_of_wide_image(tmp_path: Path):
    src = Image.new("RGB", (400, 100), (0, 0, 255))
    src.paste(Image.new("RGB", (100, 100), (255, 0, 0)), (150, 0))
    path = tmp_path / "wide.png"
    src.save(path)

    out = crop_resize_cover(path, 100, 100)

    assert out.size == (100, 100)
    assert out.getcolors() == [(100 * 100, (255, 0, 0))]


def test_crop_resize_cover_uses_center_of_tall_image(tmp_path: Path):
    src = Image.new("RGB", (100, 400), (0, 0, 255))
    src.paste(Image.new("RGB", (100, 100), (255, 0, 0)), (0, 150))
    path = tmp_path / "tall.png"
    src.save(path)

    out = crop_resize_cover(path, 100, 100)

    assert out.size == (100, 100)
    assert out.getcolors() == [(100 * 100, (255, 0, 0))]


def test_download_candidate_reads_real_pixels_from_mocked_response(tmp_path: Path):
    body = _png_bytes(40, 20, (10, 20, 30))
    response = _Response(body, headers={"Content-Length": str(len(body))})
    session = requests.Session()
    session.get = lambda *args, **kwargs: response  # type: ignore[method-assign]

    downloaded = download_candidate(_candidate(), tmp_path, session)

    assert downloaded is not None
    assert downloaded.width == 40
    assert downloaded.height == 20
    assert downloaded.phash is not None
    assert downloaded.path.exists()
    assert response.consumed is True


def test_download_candidate_reuses_cached_file_without_network(tmp_path: Path):
    body = _png_bytes(8, 8, (1, 2, 3))
    candidate = _candidate("https://cdn.example/cached.png")
    first = _Response(body, headers={"Content-Length": str(len(body))})
    session = requests.Session()
    calls = {"n": 0}

    def get(*args, **kwargs):
        calls["n"] += 1
        return first

    session.get = get  # type: ignore[method-assign]
    assert download_candidate(candidate, tmp_path, session) is not None

    def fail_get(*args, **kwargs):
        raise AssertionError("cached image should not be downloaded again")

    session.get = fail_get  # type: ignore[method-assign]
    again = download_candidate(candidate, tmp_path, session)

    assert calls["n"] == 1
    assert again is not None
    assert again.width == 8


def test_download_candidate_skips_oversized_content_length(tmp_path: Path):
    response = _Response(b"", headers={"Content-Length": str(MAX_IMAGE_BYTES + 1)})
    session = requests.Session()
    session.get = lambda *args, **kwargs: response  # type: ignore[method-assign]

    assert download_candidate(_candidate(), tmp_path, session) is None
    assert response.consumed is False
    assert list(tmp_path.iterdir()) == []


def test_download_candidate_returns_none_on_network_error(tmp_path: Path):
    session = requests.Session()

    def get(*args, **kwargs):
        raise requests.ConnectionError("offline")

    session.get = get  # type: ignore[method-assign]

    assert download_candidate(_candidate(), tmp_path, session) is None


def test_download_candidate_rejects_non_image_bytes(tmp_path: Path):
    body = b"this is not an image"
    response = _Response(body, headers={"Content-Length": str(len(body))})
    session = requests.Session()
    session.get = lambda *args, **kwargs: response  # type: ignore[method-assign]

    assert download_candidate(_candidate(), tmp_path, session) is None
    assert list(tmp_path.iterdir()) == []


def test_download_candidate_aborts_when_stream_exceeds_size_cap(tmp_path: Path):
    chunk = b"x" * (1024 * 1024)
    response = _Response(b"", headers={}, chunks=[chunk] * 31)
    session = requests.Session()
    session.get = lambda *args, **kwargs: response  # type: ignore[method-assign]

    assert download_candidate(_candidate("https://cdn.example/huge.jpg"), tmp_path, session) is None
    assert list(tmp_path.iterdir()) == []
