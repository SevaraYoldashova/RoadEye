import pytest
from PIL import Image

from app.errors import AppError
from app.imagecheck import inspect_image, sanitize_filename
from tests.conftest import JPEG, PNG, WEBP, img_bytes

MAX = 10 * 1024 * 1024


@pytest.mark.parametrize("data,fmt,mime", [(JPEG, "jpeg", "image/jpeg"), (PNG, "png", "image/png"),
                                           (WEBP, "webp", "image/webp")])
def test_valid_formats(data, fmt, mime):
    info = inspect_image(data, MAX)
    assert (info.format, info.mime, info.width, info.height) == (fmt, mime, 96, 64)


def _err(data, max_bytes=MAX):
    with pytest.raises(AppError) as e:
        inspect_image(data, max_bytes)
    return e.value


def test_wrong_type_regardless_of_name():
    e = _err(b"%PDF-1.4 this is not an image" * 10)
    assert (e.status, e.code) == (415, "unsupported_media_type")


def test_unsupported_but_real_image_format():
    e = _err(img_bytes("GIF"))
    assert e.status == 415


def test_corrupt_and_truncated():
    assert _err(JPEG[: len(JPEG) // 2]).code == "invalid_image"
    assert _err(PNG[:40] + b"\x00" * 30).status in (400, 415)


def test_empty_and_too_large():
    assert _err(b"").code == "invalid_image"
    e = _err(JPEG, max_bytes=100)
    assert (e.status, e.code) == (413, "payload_too_large")


def test_dimensions():
    assert _err(img_bytes("PNG", size=(20, 200))).code == "invalid_image"  # too small
    big = img_bytes("PNG", size=(8000, 7000), color=(0, 0, 0))  # 56 MP, compresses to almost nothing
    e = _err(big, max_bytes=50 * 1024 * 1024)
    assert e.status == 400 and "megapixels" in e.message


def test_sanitize_filename():
    assert sanitize_filename("../../etc/passwd") == "passwd"
    assert sanitize_filename("C:\\x\\a<b>.jpg") == "a_b_.jpg"
    assert sanitize_filename(None) == "upload"
    assert len(sanitize_filename("a" * 500 + ".jpg")) <= 120
