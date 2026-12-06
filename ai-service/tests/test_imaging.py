import io

import pytest
from PIL import Image

from app.errors import AppError
from app.imaging import load_image, read_limited
from conftest import img_bytes, noise_bytes, post

PX = 50_000_000


@pytest.mark.parametrize("fmt,expect", [("JPEG", "jpeg"), ("PNG", "png"), ("WEBP", "webp")])
def test_accepts_formats(fmt, expect):
    li = load_image(img_bytes(fmt), PX)
    assert li.format == expect and li.image.mode == "RGB" and (li.width, li.height) == (320, 240)


def test_rgba_and_palette_converted_to_rgb():
    buf = io.BytesIO(); Image.new("RGBA", (64, 64), (255, 0, 0, 0)).save(buf, "PNG")
    li = load_image(buf.getvalue(), PX)
    assert li.image.mode == "RGB" and li.image.getpixel((1, 1)) == (255, 255, 255)  # transparent -> white


def test_metadata_stripped():
    exif = Image.Exif(); exif[0x010F] = "SecretCam"
    li = load_image(img_bytes("JPEG", exif=exif), PX)
    assert not li.image.info and len(li.image.getexif()) == 0


def test_exif_orientation_applied():
    exif = Image.Exif(); exif[0x0112] = 6
    li = load_image(img_bytes("JPEG", size=(200, 100), exif=exif), PX)
    assert (li.width, li.height) == (100, 200)


@pytest.mark.parametrize("fmt", ["GIF", "BMP", "TIFF"])
def test_unsupported_formats_415(fmt):
    with pytest.raises(AppError) as e:
        load_image(img_bytes(fmt), PX)
    assert e.value.status == 415 and e.value.code == "unsupported_media_type"


def test_text_named_jpg_415():
    with pytest.raises(AppError) as e:
        load_image(b"hello, definitely not an image" * 10, PX)
    assert e.value.status == 415


@pytest.mark.parametrize("fmt", ["JPEG", "PNG"])
def test_truncated_400(fmt):
    data = noise_bytes(fmt)
    with pytest.raises(AppError) as e:
        load_image(data[: len(data) // 2], PX)
    assert e.value.status == 400 and e.value.code == "invalid_image"


def test_corrupt_body_400():
    data = bytearray(noise_bytes("PNG"))
    data[60:200] = b"\x00" * 140   # trash IDAT/CRC
    with pytest.raises(AppError) as e:
        load_image(bytes(data), PX)
    assert e.value.status == 400


def test_zero_bytes_400():
    with pytest.raises(AppError) as e:
        read_limited(io.BytesIO(b""), 1000)
    assert e.value.status == 400 and e.value.code == "invalid_image"


def test_oversize_413_aborts_early():
    class Counting(io.BytesIO):
        total = 0
        def read(self, n=-1):
            b = super().read(n); Counting.total += len(b); return b
    f = Counting(b"x" * 10_000_000)
    with pytest.raises(AppError) as e:
        read_limited(f, 100_000)
    assert e.value.status == 413 and Counting.total < 1_000_000


@pytest.mark.parametrize("limit", [1_000_000, 100_000])  # > limit (warning) and > 2x limit (error)
def test_decompression_bomb_413(limit):
    data = img_bytes("PNG", size=(3000, 3000))
    with pytest.raises(AppError) as e:
        load_image(data, limit)
    assert e.value.status == 413


@pytest.mark.parametrize("size", [(31, 200), (200, 10), (1, 1)])
def test_tiny_400(size):
    with pytest.raises(AppError) as e:
        load_image(img_bytes("PNG", size=size), PX)
    assert e.value.status == 400 and e.value.code == "invalid_image"


def test_min_size_accepted():
    assert load_image(img_bytes("PNG", size=(32, 32)), PX).width == 32


# ---- through the API (envelope shape + status)
def test_api_statuses(demo_client):
    cases = [
        (b"", 400, "invalid_image"),
        (img_bytes("GIF"), 415, "unsupported_media_type"),
        (img_bytes("BMP"), 415, "unsupported_media_type"),
        (b"just text", 415, "unsupported_media_type"),
        (noise_bytes("JPEG")[:500], 400, "invalid_image"),
        (img_bytes("PNG", size=(10, 10)), 400, "invalid_image"),
    ]
    for data, status, code in cases:
        r = post(demo_client, data)
        assert r.status_code == status, (code, r.text)
        body = r.json()
        assert set(body) == {"error"} and body["error"]["code"] == code and body["error"]["message"]
        assert "Traceback" not in r.text


def test_api_oversize_413(real_client_factory):
    from conftest import FakeModel
    c = real_client_factory(FakeModel(), max_image_bytes=2048)
    r = post(c, noise_bytes("PNG", (64, 64)) + b"\0" * 3000)
    assert r.status_code == 413 and r.json()["error"]["code"] == "payload_too_large"


def test_api_bomb(real_client_factory):
    from conftest import FakeModel
    c = real_client_factory(FakeModel(), max_image_pixels=10_000)
    r = post(c, img_bytes("PNG", size=(500, 500)), "a.png", "image/png")
    assert r.status_code == 413 and r.json()["error"]["code"] == "payload_too_large"
