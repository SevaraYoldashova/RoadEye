"""Image validation (defence in depth) and annotation drawing (Pillow only)."""
from __future__ import annotations

import base64
import io
import warnings
from dataclasses import dataclass
from functools import lru_cache
from typing import BinaryIO, List, Optional

from PIL import Image, ImageDraw, ImageFont, ImageOps, UnidentifiedImageError

from .errors import AppError
from .labels import CATEGORY_COLORS, CATEGORY_LABELS

# Ultralytics monkeypatches Image.open (HEIC fallback via pi_heif); keep the pristine Pillow one.
_pil_open = Image.open

ALLOWED_FORMATS = {"JPEG": "jpeg", "PNG": "png", "WEBP": "webp"}
MIN_SIDE = 32
MAX_OUTPUT_SIDE = 1600
JPEG_QUALITY = 88
CHUNK = 64 * 1024


@dataclass
class LoadedImage:
    image: Image.Image  # RGB, EXIF-orientation applied, metadata stripped
    format: str  # jpeg | png | webp
    width: int
    height: int


def read_limited(fileobj: BinaryIO, max_bytes: int) -> bytes:
    """Read in chunks and abort as soon as the limit is exceeded (413)."""
    buf = bytearray()
    while True:
        chunk = fileobj.read(CHUNK)
        if not chunk:
            break
        buf += chunk
        if len(buf) > max_bytes:
            raise AppError(413, "payload_too_large", f"Image exceeds the maximum size of {max_bytes} bytes")
    if not buf:
        raise AppError(400, "invalid_image", "Uploaded image is empty")
    return bytes(buf)


def _bomb() -> AppError:
    return AppError(413, "payload_too_large", "Image dimensions exceed the maximum allowed pixel count")


def load_image(data: bytes, max_pixels: int) -> LoadedImage:
    Image.MAX_IMAGE_PIXELS = max_pixels
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            probe = _pil_open(io.BytesIO(data))
            fmt = probe.format
            if fmt not in ALLOWED_FORMATS:
                raise AppError(415, "unsupported_media_type",
                               f"Unsupported image format {fmt}; only JPEG, PNG and WebP are accepted")
            w, h = probe.size
            if w * h > max_pixels:
                raise _bomb()
            probe.verify()  # verify() invalidates the object: reopen to decode
            img = _pil_open(io.BytesIO(data))
            img.load()
    except AppError:
        raise
    except (Image.DecompressionBombError, Image.DecompressionBombWarning):
        raise _bomb()
    except (UnidentifiedImageError, ImportError):
        raise AppError(415, "unsupported_media_type",
                       "File is not a recognisable image; only JPEG, PNG and WebP are accepted")
    except Exception:  # truncated / corrupt (OSError, SyntaxError, ValueError, ...)
        raise AppError(400, "invalid_image", "Image is corrupt or could not be decoded")

    try:
        img = ImageOps.exif_transpose(img)
        if img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info):
            rgba = img.convert("RGBA")
            bg = Image.new("RGB", rgba.size, (255, 255, 255))
            bg.paste(rgba, mask=rgba.getchannel("A"))
            img = bg
        else:
            img = img.convert("RGB")
        img.info = {}  # strip metadata
    except Exception:
        raise AppError(400, "invalid_image", "Image is corrupt or could not be decoded")

    if min(img.size) < MIN_SIDE:
        raise AppError(400, "invalid_image", f"Image is too small (minimum {MIN_SIDE}px per side)")
    return LoadedImage(image=img, format=ALLOWED_FORMATS[fmt], width=img.width, height=img.height)


# ---------------------------------------------------------------- drawing

_FONT_PATHS = (
    "DejaVuSans-Bold.ttf",
    "DejaVuSans.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf",
)


@lru_cache(maxsize=64)
def get_font(size: int):
    for p in _FONT_PATHS:
        try:
            return ImageFont.truetype(p, size)
        except OSError:
            continue
    try:
        return ImageFont.load_default(size=size)  # Pillow >= 10.1, bundled, no network
    except TypeError:  # pragma: no cover - very old Pillow
        return ImageFont.load_default()


def _hex(c: str):
    c = c.lstrip("#")
    return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))


def _text_w(draw, text, font) -> float:
    return draw.textlength(text, font=font)


def _dashed_rect(draw, box, color, width, dash):
    x0, y0, x1, y1 = box
    def hline(y, xa, xb):
        x = xa
        while x < xb:
            draw.line([(x, y), (min(x + dash, xb), y)], fill=color, width=width)
            x += dash * 2
    def vline(x, ya, yb):
        y = ya
        while y < yb:
            draw.line([(x, y), (x, min(y + dash, yb))], fill=color, width=width)
            y += dash * 2
    hline(y0, x0, x1); hline(y1, x0, x1); vline(x0, y0, y1); vline(x1, y0, y1)


def _wrap(draw, text, font, max_w):
    lines, cur = [], ""
    for word in text.split():
        t = (cur + " " + word).strip()
        if _text_w(draw, t, font) <= max_w or not cur:
            cur = t
        else:
            lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines


def _banner(img: Image.Image, text: str) -> None:
    draw = ImageDraw.Draw(img)
    w = img.width
    size = max(9, min(28, int(w * 0.03)))
    font = get_font(size)
    while size > 9 and _text_w(draw, text, font) > w - 12:
        size -= 1
        font = get_font(size)
    lines = _wrap(draw, text, font, w - 12)
    lh = size + 4
    h = lh * len(lines) + 8
    draw.rectangle([0, 0, w, h], fill=(185, 28, 28))
    for i, line in enumerate(lines):
        tw = _text_w(draw, line, font)
        draw.text(((w - tw) / 2, 4 + i * lh), line, fill=(255, 255, 255), font=font)


def annotate(
    src: Image.Image,
    detections: List[dict],
    *,
    demo: bool,
    banner_text: Optional[str] = None,
) -> str:
    """Draw boxes on a (downscaled) copy; return base64 JPEG. `detections` are response dicts."""
    img = src.convert("RGB")
    scale = MAX_OUTPUT_SIDE / max(img.size)
    if scale < 1:
        img = img.resize((max(1, round(img.width * scale)), max(1, round(img.height * scale))), Image.LANCZOS)
    else:
        img = img.copy()
    W, H = img.size
    draw = ImageDraw.Draw(img)
    lw = max(2, round(max(W, H) / 400))
    fsize = max(11, min(30, round(max(W, H) / 55)))
    font = get_font(fsize)

    for d in detections:
        b = d["bbox"]
        x0, y0 = b["x"] * W, b["y"] * H
        x1, y1 = (b["x"] + b["width"]) * W, (b["y"] + b["height"]) * H
        color = _hex(CATEGORY_COLORS.get(d["category"], CATEGORY_COLORS["other_damage"]))
        if demo:
            _dashed_rect(draw, (x0, y0, x1, y1), color, lw, max(6, lw * 3))
        else:
            draw.rectangle([x0, y0, x1, y1], outline=color, width=lw)
        label = f'{CATEGORY_LABELS.get(d["category"], d["category"])} {round(d["confidence"] * 100)}%'
        if demo:
            label = "DEMO " + label
        tw = _text_w(draw, label, font)
        th = fsize + 4
        tx = min(max(0, x0), max(0, W - tw - 6))
        ty = y0 - th if y0 - th >= 0 else min(y0, H - th)
        draw.rectangle([tx, ty, tx + tw + 6, ty + th], fill=color)
        draw.text((tx + 3, ty + 1), label, fill=(255, 255, 255), font=font)

    if demo:
        _banner(img, banner_text or "DEMO - sample detections, not real AI output")
    elif not detections:
        cap = "No damage detected above threshold"
        cf = get_font(max(11, min(22, round(W / 45))))
        tw = _text_w(draw, cap, cf)
        h = cf.size + 8 if hasattr(cf, "size") else 20
        y = H - h - 6
        draw.rectangle([6, y, 6 + tw + 12, y + h], fill=(11, 31, 58))
        draw.text((12, y + 3), cap, fill=(255, 255, 255), font=cf)

    out = io.BytesIO()
    img.save(out, format="JPEG", quality=JPEG_QUALITY, optimize=True)
    return base64.b64encode(out.getvalue()).decode("ascii")
