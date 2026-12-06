"""Upload validation: the format is sniffed from the bytes, never from the filename or declared content type."""
from __future__ import annotations

import io
import re
import unicodedata
from dataclasses import dataclass

from PIL import Image, UnidentifiedImageError

from app.errors import AppError

# Dimensions are checked from the header before decoding, so Pillow's own bomb guard is redundant.
Image.MAX_IMAGE_PIXELS = None

MAX_PIXELS = 50_000_000
MIN_SIDE = 32
_FORMATS = {"JPEG": ("jpeg", "image/jpeg", ".jpg"), "PNG": ("png", "image/png", ".png"),
            "WEBP": ("webp", "image/webp", ".webp")}


@dataclass(frozen=True)
class ImageInfo:
    format: str     # jpeg | png | webp
    mime: str
    ext: str        # with dot
    width: int
    height: int
    size_bytes: int


def inspect_image(data: bytes, max_bytes: int) -> ImageInfo:
    if len(data) == 0:
        raise AppError(400, "invalid_image", "The uploaded file is empty")
    if len(data) > max_bytes:
        raise AppError(413, "payload_too_large", f"Image exceeds the maximum size of {max_bytes} bytes")
    try:
        img = Image.open(io.BytesIO(data))
    except UnidentifiedImageError:
        raise AppError(415, "unsupported_media_type", "File is not a recognised image; use JPEG, PNG or WebP") from None
    except Exception:
        raise AppError(400, "invalid_image", "The image could not be read") from None
    try:
        fmt = _FORMATS.get(img.format or "")
        if fmt is None:
            raise AppError(415, "unsupported_media_type",
                           f"Unsupported image format {img.format}; use JPEG, PNG or WebP")
        width, height = img.size
        if min(width, height) < MIN_SIDE:
            raise AppError(400, "invalid_image", f"Image is too small; each side must be at least {MIN_SIDE}px")
        if width * height > MAX_PIXELS:
            raise AppError(400, "invalid_image", f"Image is too large; at most {MAX_PIXELS // 1_000_000} megapixels")
        try:
            img.load()  # full decode: catches truncated / corrupt data
        except Exception:
            raise AppError(400, "invalid_image", "The image is corrupt or truncated") from None
        return ImageInfo(fmt[0], fmt[1], fmt[2], width, height, len(data))
    finally:
        img.close()


def sanitize_filename(name: str | None) -> str:
    """Metadata only: the stored file always gets a random name."""
    name = (name or "").replace("\\", "/").rsplit("/", 1)[-1]
    name = unicodedata.normalize("NFKC", name)
    name = "".join(c for c in name if c.isprintable())
    name = re.sub(r"[^\w.\- ()]", "_", name, flags=re.UNICODE).strip(" .")
    return name[:120] or "upload"
