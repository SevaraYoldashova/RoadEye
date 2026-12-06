import hashlib
import http.server
import socketserver
import sys
import threading
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import download_model as dm  # noqa: E402

PAYLOAD = b"\x80\x04fake-weights" * 100_000  # ~1.4 MB


@pytest.fixture
def server(tmp_path):
    (tmp_path / "w.pt").write_bytes(PAYLOAD)
    (tmp_path / "small.pt").write_bytes(b"<html>404</html>")

    class H(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *a, **k): super().__init__(*a, directory=str(tmp_path), **k)
        def log_message(self, *a): pass

    srv = socketserver.TCPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_address[1]}"
    srv.shutdown(); srv.server_close()


def test_download_ok_atomic_sha(server, tmp_path):
    dest = tmp_path / "out" / "best.pt"
    size, digest = dm.download(server + "/w.pt", dest, allow_http=True)
    assert size == len(PAYLOAD) and digest == hashlib.sha256(PAYLOAD).hexdigest()
    assert dest.read_bytes() == PAYLOAD
    assert not list(dest.parent.glob("*.part"))


def test_too_small_rejected_no_leftovers(server, tmp_path):
    dest = tmp_path / "best.pt"
    with pytest.raises(dm.DownloadError, match="only"):
        dm.download(server + "/small.pt", dest, allow_http=True)
    assert not dest.exists() and not list(tmp_path.glob("best.pt*"))


def test_existing_dest_untouched_on_failure(server, tmp_path):
    dest = tmp_path / "best.pt"; dest.write_bytes(b"old")
    with pytest.raises(Exception):
        dm.download(server + "/missing.pt", dest, allow_http=True)
    assert dest.read_bytes() == b"old" and not list(tmp_path.glob("*.part"))


@pytest.mark.parametrize("url", ["http://example.com/a.pt", "ftp://x/a.pt", "file:///etc/passwd", "/etc/passwd"])
def test_refuses_non_https(url, tmp_path):
    with pytest.raises(dm.DownloadError, match="non-https"):
        dm.download(url, tmp_path / "x.pt")
    assert not (tmp_path / "x.pt").exists()


def test_file_url_only_behind_flag(tmp_path):
    src = tmp_path / "src.pt"; src.write_bytes(PAYLOAD)
    dest = tmp_path / "d.pt"
    size, _ = dm.download(src.as_uri(), dest, allow_file=True)
    assert size == len(PAYLOAD)
    assert dm.main(["--url", src.as_uri(), "--dest", str(tmp_path / "e.pt")]) == 2   # flag absent -> refused
    assert dm.main(["--url", src.as_uri(), "--dest", str(tmp_path / "e.pt"), "--allow-file-url"]) == 0


def test_main_prints_warning_size_sha(tmp_path, capsys):
    src = tmp_path / "src.pt"; src.write_bytes(PAYLOAD)
    assert dm.main(["--url", src.as_uri(), "--dest", str(tmp_path / "o.pt"), "--allow-file-url"]) == 0
    cap = capsys.readouterr()
    assert "AGPL-3.0" in cap.err and "pickle" in cap.err
    assert hashlib.sha256(PAYLOAD).hexdigest() in cap.out and "bytes" in cap.out


def test_default_url():
    assert dm.DEFAULT_URL == "https://huggingface.co/TamAko783/YOLO26n_RDD_Base/resolve/main/YOLO26n_RDD_Base.pt"
