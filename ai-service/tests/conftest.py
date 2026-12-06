import base64
import io
import sys
import threading
import time
from dataclasses import replace
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.config import Settings  # noqa: E402
from app.inference import Detector, ModelState  # noqa: E402
from app.labels import LabelMapper  # noqa: E402
from app.main import create_app  # noqa: E402

RDD_NAMES = {0: "D00 Longitudinal", 1: "D10 Transverse", 2: "D20 Alligator", 3: "D40 Pothole"}


def img_bytes(fmt="JPEG", size=(320, 240), color=(120, 120, 120), **kw) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", size, color).save(buf, format=fmt, **kw)
    return buf.getvalue()


def noise_bytes(fmt="JPEG", size=(256, 256)) -> bytes:
    import os
    buf = io.BytesIO()
    Image.frombytes("RGB", size, os.urandom(size[0] * size[1] * 3)).save(buf, format=fmt)
    return buf.getvalue()


def decode_b64(b64: str) -> Image.Image:
    im = Image.open(io.BytesIO(base64.b64decode(b64)))
    im.load()
    return im


class _Boxes:
    def __init__(self, rows):
        self.xyxy = [r[:4] for r in rows]
        self.conf = [r[4] for r in rows]
        self.cls = [r[5] for r in rows]


class _Result:
    def __init__(self, rows, names):
        self.boxes = _Boxes(rows)
        self.names = names


class FakeModel:
    """Mimics ultralytics: predict() -> [Result] with boxes.xyxy/conf/cls and names."""

    def __init__(self, rows=(), names=None, delay=0.0):
        self.rows = list(rows)
        self.names = names or dict(RDD_NAMES)
        self.delay = delay
        self.calls = []
        self.active = 0
        self.max_active = 0
        self._g = threading.Lock()

    def predict(self, source, **kw):
        with self._g:
            self.active += 1
            self.max_active = max(self.max_active, self.active)
        try:
            self.calls.append((source, kw))
            if self.delay:
                time.sleep(self.delay)
            return [_Result(self.rows, self.names)]
        finally:
            with self._g:
                self.active -= 1


def make_settings(**kw) -> Settings:
    return replace(Settings(), **kw)


def make_detector(settings, fake: FakeModel, override=None) -> Detector:
    mapper = LabelMapper(override)
    mapping, unmapped = mapper.describe(fake.names.values())
    st = ModelState("model", fake, dict(fake.names), mapper, None, mapping, unmapped, "cpu")
    return Detector(settings, st)


@pytest.fixture
def demo_client(tmp_path):
    s = make_settings(model_path=str(tmp_path / "missing.pt"), demo_mode="auto")
    with TestClient(create_app(s)) as c:
        yield c


@pytest.fixture
def unavailable_client(tmp_path):
    s = make_settings(model_path=str(tmp_path / "missing.pt"), demo_mode="false")
    with TestClient(create_app(s)) as c:
        yield c


@pytest.fixture
def real_client_factory():
    clients = []

    def factory(fake, override=None, **kw):
        s = make_settings(**kw)
        c = TestClient(create_app(s, make_detector(s, fake, override)))
        c.__enter__()
        clients.append(c)
        return c

    yield factory
    for c in clients:
        c.__exit__(None, None, None)


def post(client, data: bytes, name="x.jpg", ctype="image/jpeg", **form):
    return client.post("/v1/detect", files={"image": (name, data, ctype)}, data={k: str(v) for k, v in form.items()})
