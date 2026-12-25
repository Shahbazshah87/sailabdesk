"""Polite HTTP: at most two requests in flight per host, backoff on 429/5xx."""
import io
import random
import threading
import time
from collections import defaultdict
from urllib.parse import urlparse

import requests

MAX_PER_HOST = 2
_gates = defaultdict(lambda: threading.BoundedSemaphore(MAX_PER_HOST))
_local = threading.local()


def _session():
    if not hasattr(_local, "s"):
        _local.s = requests.Session()
        _local.s.headers["User-Agent"] = "research-download/1.0"
    return _local.s


def get(url, ranges=None, timeout=90, tries=25):
    """GET bytes. `ranges` lists inclusive (start, end) pairs; ("", n) means the last n bytes.

    25 tries ride out about 20 minutes without a connection."""
    headers = {}
    if ranges:
        headers["Range"] = "bytes=" + ",".join(f"{a}-{b}" for a, b in ranges)
    for attempt in range(tries):
        wait = min(60, 2**attempt) + random.random()
        try:
            with _gates[urlparse(url).netloc]:
                r = _session().get(url, headers=headers, timeout=timeout)
            if r.status_code in (200, 206):
                if ranges and r.status_code != 206:
                    raise RuntimeError(f"server ignored the byte range: {url}")
                return r
            if r.status_code == 404:
                raise FileNotFoundError(url)
            if r.status_code not in (429, 500, 502, 503, 504):
                raise RuntimeError(f"HTTP {r.status_code}: {url}")
            wait = max(wait, float(r.headers.get("Retry-After") or 0))
        except requests.RequestException:
            if attempt == tries - 1:
                raise
        time.sleep(wait)
    raise RuntimeError(f"gave up after {tries} tries: {url}")


class RangeFile(io.RawIOBase):
    """A remote file that downloads only the parts that are read."""

    def __init__(self, url):
        self.url, self.pos = url, 0
        self.size = int(get(url, [(0, 0)]).headers["Content-Range"].split("/")[1])

    def readable(self):
        return True

    def seekable(self):
        return True

    def tell(self):
        return self.pos

    def seek(self, offset, whence=0):
        self.pos = {0: 0, 1: self.pos, 2: self.size}[whence] + offset
        return self.pos

    def readinto(self, buffer):
        n = min(len(buffer), self.size - self.pos)
        if n <= 0:
            return 0
        blob = get(self.url, [(self.pos, self.pos + n - 1)]).content
        buffer[:len(blob)] = blob
        self.pos += len(blob)
        return len(blob)
