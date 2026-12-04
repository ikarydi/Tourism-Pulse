"""Pure parsing: snapshot links from the index page, and one snapshot's
summary listings CSV reduced to aggregates."""

import csv
import io
import re
import statistics
from collections import Counter
from dataclasses import dataclass, field
from datetime import date

# Path slug of each EU country on data.insideairbnb.com -> ISO code.
EU_COUNTRY_SLUGS: dict[str, str] = {
    "austria": "AT", "belgium": "BE", "bulgaria": "BG", "croatia": "HR", "cyprus": "CY",
    "czech-republic": "CZ", "denmark": "DK", "estonia": "EE", "finland": "FI",
    "france": "FR", "germany": "DE", "greece": "GR", "hungary": "HU", "ireland": "IE",
    "italy": "IT", "latvia": "LV", "lithuania": "LT", "luxembourg": "LU", "malta": "MT",
    "the-netherlands": "NL", "netherlands": "NL", "poland": "PL", "portugal": "PT",
    "romania": "RO", "slovakia": "SK", "slovenia": "SI", "spain": "ES", "sweden": "SE",
}  # fmt: skip

# Listing prices are in the country's currency; the rest of the EU uses EUR.
CURRENCIES: dict[str, str] = {
    "CZ": "CZK", "DK": "DKK", "HU": "HUF", "PL": "PLN", "RO": "RON", "SE": "SEK",
}  # fmt: skip

_SNAPSHOT_LINK = re.compile(
    r"https?://data\.insideairbnb\.com/"
    r"(?P<country>[a-z-]+)/(?P<region>[a-z0-9-]+)/(?P<city>[a-z0-9-]+)/"
    r"(?P<date>\d{4}-\d{2}-\d{2})/visualisations/listings\.csv\b"
)

# A median price is kept only when most listings show one: recent snapshots
# leave the price empty for listings without a bookable date.
MIN_PRICE_COVERAGE = 0.5


@dataclass(frozen=True)
class Snapshot:
    country_code: str
    country_slug: str
    region_slug: str
    city_slug: str
    snapshot_date: date
    url: str

    @property
    def area_name(self) -> str:
        return self.city_slug.replace("-", " ").title()

    @property
    def key(self) -> str:
        return f"{self.country_slug}/{self.region_slug}/{self.city_slug}"


@dataclass
class Aggregate:
    listings: int
    entire_home_share: float
    multi_listing_host_share: float
    active_listings: int
    median_availability_365: float
    median_price: float | None
    latitude: float | None
    longitude: float | None
    by_room_type: dict[str, int] = field(default_factory=dict)


def parse_index(html: str) -> list[Snapshot]:
    """Every EU snapshot linked from the index, oldest first, one per area and date."""
    found: dict[tuple[str, date], Snapshot] = {}
    for match in _SNAPSHOT_LINK.finditer(html):
        code = EU_COUNTRY_SLUGS.get(match["country"])
        if code is None:
            continue
        snapshot = Snapshot(
            country_code=code,
            country_slug=match["country"],
            region_slug=match["region"],
            city_slug=match["city"],
            snapshot_date=date.fromisoformat(match["date"]),
            url=match.group(0),
        )
        found[(snapshot.key, snapshot.snapshot_date)] = snapshot
    return sorted(found.values(), key=lambda s: (s.snapshot_date, s.key))


class FormatChangedError(ValueError):
    """The summary file no longer has a column this adapter relies on."""


REQUIRED_COLUMNS = (
    "room_type",
    "calculated_host_listings_count",
    "availability_365",
    "number_of_reviews_ltm",
    "price",
    "latitude",
    "longitude",
)


def _number(text: str | None) -> float | None:
    if text is None:
        return None
    cleaned = text.replace("$", "").replace(",", "").strip()
    try:
        return float(cleaned)
    except ValueError:
        return None


def parse_listings(text: str) -> Aggregate | None:
    """Aggregates of one summary listings CSV; None when it has no rows.
    Personal columns (host_name, host_id, id, name) are never read."""
    reader = csv.DictReader(io.StringIO(text))
    missing = [c for c in REQUIRED_COLUMNS if c not in (reader.fieldnames or [])]
    if missing:
        raise FormatChangedError(f"Inside Airbnb listings file lacks columns: {missing}")
    room_types: Counter[str] = Counter()
    multi = active = 0
    availability: list[float] = []
    prices: list[float] = []
    latitudes: list[float] = []
    longitudes: list[float] = []
    rows = 0
    for row in reader:
        rows += 1
        room_types[row["room_type"] or "Unknown"] += 1
        if (_number(row["calculated_host_listings_count"]) or 0) > 1:
            multi += 1
        if (_number(row["number_of_reviews_ltm"]) or 0) > 0:
            active += 1
        if (days := _number(row["availability_365"])) is not None:
            availability.append(days)
        if (price := _number(row["price"])) is not None and price > 0:
            prices.append(price)
        latitude, longitude = _number(row["latitude"]), _number(row["longitude"])
        if latitude is not None and longitude is not None:
            latitudes.append(latitude)
            longitudes.append(longitude)
    if rows == 0:
        return None
    return Aggregate(
        listings=rows,
        entire_home_share=room_types.get("Entire home/apt", 0) / rows,
        multi_listing_host_share=multi / rows,
        active_listings=active,
        median_availability_365=statistics.median(availability) if availability else 0.0,
        median_price=(
            statistics.median(prices) if len(prices) >= MIN_PRICE_COVERAGE * rows else None
        ),
        latitude=statistics.median(latitudes) if latitudes else None,
        longitude=statistics.median(longitudes) if longitudes else None,
        by_room_type=dict(room_types),
    )
