#!/usr/bin/env python3
"""Download road-damage weights to models/best.pt (stdlib only).

    python scripts/download_model.py                      # default RDD model
    python scripts/download_model.py --url https://.../x.pt --dest models/best.pt

WARNING: .pt files are Python pickles; loading one can execute arbitrary code.
Only download weights from sources you trust and verify the printed sha256.
The default model (TamAko783/YOLO26n_RDD_Base) and Ultralytics are AGPL-3.0:
check the licence (and the training-dataset licence) before commercial use.
"""
from __future__ import annotations

import argparse
import hashlib
import os
import sys
import tempfile
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Tuple

DEFAULT_URL = "https://huggingface.co/TamAko783/YOLO26n_RDD_Base/resolve/main/YOLO26n_RDD_Base.pt"
DEFAULT_DEST = Path(__file__).resolve().parent.parent / "models" / "best.pt"
MIN_BYTES = 1_000_000  # 1 MB sanity check
MAX_BYTES = 500 * 1024 * 1024
CHUNK = 1 << 16

WARNING = """\
WARNING: .pt weight files are pickles and can execute code when loaded. Only use weights
from a source you trust. The default model and Ultralytics are licensed AGPL-3.0; verify the
licence and the training-dataset licence before any commercial use."""


class DownloadError(Exception):
    pass


def validate_url(url: str, allow_file: bool = False) -> None:
    scheme = urllib.parse.urlparse(url).scheme.lower()
    if scheme == "https":
        return
    if scheme == "file" and allow_file:
        return
    raise DownloadError(f"refusing non-https URL (scheme {scheme!r}); only https is allowed")


def download(url: str, dest: Path, *, allow_file: bool = False, allow_http: bool = False,
             min_bytes: int = MIN_BYTES, timeout: float = 60.0) -> Tuple[int, str]:
    """Download url to dest atomically. Returns (size_bytes, sha256). `allow_http` is for tests only."""
    if allow_http and urllib.parse.urlparse(url).scheme.lower() == "http":
        pass
    else:
        validate_url(url, allow_file)
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=dest.name + ".", suffix=".part", dir=dest.parent)
    tmp = Path(tmp_name)
    sha, size = hashlib.sha256(), 0
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "roadeye-model-downloader"})
        with os.fdopen(fd, "wb") as out, urllib.request.urlopen(req, timeout=timeout) as resp:
            while True:
                chunk = resp.read(CHUNK)
                if not chunk:
                    break
                size += len(chunk)
                if size > MAX_BYTES:
                    raise DownloadError(f"download exceeds {MAX_BYTES} bytes; aborting")
                sha.update(chunk)
                out.write(chunk)
        if size < min_bytes:
            raise DownloadError(f"downloaded file is only {size} bytes (< {min_bytes}); "
                                "probably an error page or wrong URL")
        os.replace(tmp, dest)  # atomic
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise
    return size, sha.hexdigest()


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--url", default=DEFAULT_URL)
    p.add_argument("--dest", default=str(DEFAULT_DEST))
    p.add_argument("--allow-file-url", action="store_true", help=argparse.SUPPRESS)
    args = p.parse_args(argv)
    print(WARNING, file=sys.stderr)
    try:
        size, digest = download(args.url, Path(args.dest), allow_file=args.allow_file_url)
    except DownloadError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    except Exception as e:
        print(f"error: download failed: {type(e).__name__}: {e}", file=sys.stderr)
        return 1
    print(f"saved {args.dest}\nsize:   {size} bytes ({size / 1e6:.2f} MB)\nsha256: {digest}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
