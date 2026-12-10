#!/usr/bin/env python3
"""Download a temporary HTTPS Maya source file without logging its URL."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import os
import re
import shutil
import sys
import urllib.parse
import urllib.request
from pathlib import Path


MAX_BYTES = 500 * 1024 * 1024


def normalise_url(url: str) -> str:
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme != "https":
        raise ValueError("Only HTTPS source URLs are accepted.")
    if "drive.google.com" in (parsed.hostname or ""):
        file_id = None
        match = re.search(r"/file/d/([^/]+)", parsed.path)
        if match:
            file_id = match.group(1)
        if not file_id:
            file_id = urllib.parse.parse_qs(parsed.query).get("id", [None])[0]
        if file_id:
            return "https://drive.google.com/uc?export=download&id=" + urllib.parse.quote(file_id)
    return url


def fetch(url: str, destination: Path) -> None:
    request = urllib.request.Request(
        url,
        headers={"User-Agent": "Mozilla/5.0 (compatible; NEMA-MA-to-FBX/1.0)"},
    )
    with urllib.request.urlopen(request, timeout=90) as response:
        content_type = response.headers.get("Content-Type", "")
        if "text/html" in content_type.lower():
            body = response.read(2 * 1024 * 1024)
            html = body.decode("utf-8", errors="ignore")
            token = re.search(r"[?&]confirm=([0-9A-Za-z_]+)", html)
            if token:
                parsed = urllib.parse.urlparse(url)
                query = urllib.parse.parse_qs(parsed.query)
                query["confirm"] = [token.group(1)]
                retry_url = urllib.parse.urlunparse(
                    parsed._replace(query=urllib.parse.urlencode(query, doseq=True))
                )
                request = urllib.request.Request(
                    retry_url,
                    headers={"User-Agent": "Mozilla/5.0 (compatible; NEMA-MA-to-FBX/1.0)"},
                )
                response.close()
                with urllib.request.urlopen(request, timeout=90) as retry:
                    _stream_response(retry, destination)
                return
            raise ValueError("The URL returned an HTML page, not a file. Use a direct download link.")
        _stream_response(response, destination)


def _stream_response(response, destination: Path) -> None:
    total = 0
    with destination.open("wb") as output:
        while True:
            chunk = response.read(1024 * 1024)
            if not chunk:
                break
            total += len(chunk)
            if total > MAX_BYTES:
                raise ValueError("Source file exceeds the 500 MiB safety limit.")
            output.write(chunk)
    if total < 1024:
        raise ValueError("Downloaded source is unexpectedly small.")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--sha256", default="")
    parser.add_argument("--filename", default="source.ma")
    args = parser.parse_args()

    destination = Path(args.output)
    raw_path = destination.with_suffix(destination.suffix + ".download")
    try:
        fetch(normalise_url(args.url), raw_path)
        raw_sha = hashlib.sha256(raw_path.read_bytes()).hexdigest()
        if args.sha256 and raw_sha.lower() != args.sha256.strip().lower():
            raise ValueError("Source SHA-256 does not match the supplied checksum.")

        with raw_path.open("rb") as handle:
            magic = handle.read(2)
        if magic == b"\x1f\x8b":
            with gzip.open(raw_path, "rb") as src, destination.open("wb") as dst:
                shutil.copyfileobj(src, dst)
            raw_path.unlink(missing_ok=True)
        else:
            raw_path.replace(destination)

        with destination.open("rb") as handle:
            header = handle.read(4096)
        if b"Maya ASCII" not in header and b"//Maya ASCII" not in header:
            raise ValueError("Downloaded file does not look like a Maya ASCII scene.")
        print("Source validated: Maya ASCII; bytes=%d; sha256=%s" %
              (destination.stat().st_size, hashlib.sha256(destination.read_bytes()).hexdigest()))
        return 0
    except Exception as exc:
        raw_path.unlink(missing_ok=True)
        destination.unlink(missing_ok=True)
        print("Source download/validation failed: %s" % exc, file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
