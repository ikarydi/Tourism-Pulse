"""Downloads: the Get the Data index page and one snapshot's summary
listings file (visualisations/listings.csv, a few MB per city)."""

import time
import urllib.request

INDEX_URL = "https://insideairbnb.com/get-the-data/"
USER_AGENT = "TourismPulse/1.0 (https://github.com/ikarydi/Tourism-Pulse)"


def _get(url: str) -> str:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(request, timeout=120) as response:  # noqa: S310
                return response.read().decode("utf-8")
        except OSError:
            if attempt == 3:
                raise
            time.sleep(10 * 2**attempt)
    raise RuntimeError("unreachable")


def fetch_index() -> str:
    return _get(INDEX_URL)


def fetch_listings(url: str) -> str:
    text = _get(url)
    time.sleep(2.0)  # Inside Airbnb is a small non-profit: one file at a time
    return text
