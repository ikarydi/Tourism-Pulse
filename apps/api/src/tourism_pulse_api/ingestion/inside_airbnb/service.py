"""Matching snapshots to places, and writing the aggregates."""

import math
import re
import unicodedata
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from tourism_pulse_api.db.models import Place, Signal, SignalBreakdown
from tourism_pulse_api.ingestion.eurostat.parser import eurostat_geo_code
from tourism_pulse_api.ingestion.inside_airbnb.parser import CURRENCIES, Aggregate, Snapshot

SOURCE_NAME = "inside_airbnb"
SOURCE_URL = "https://insideairbnb.com/get-the-data/"
LISTINGS_SIGNAL = "str_listings"

# Most specific first: a curated destination beats the city, then the
# NUTS region and area of the same name.
_TYPE_ORDER = {"destination": 0, "city": 1, "region": 2, "area": 3}
MAX_MATCH_KM = 25.0


def slug(text: str) -> str:
    plain = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", plain.lower()).strip("-")


def _km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * 6371.0 * math.asin(math.sqrt(a))


def country_places(db: Session) -> dict[str, list[Place]]:
    """Eurostat country code (EL for Greece) -> the places Inside Airbnb
    areas can attach to. Destinations store ISO or Eurostat codes; both map
    to the same key."""
    out: dict[str, list[Place]] = {}
    for place in db.scalars(select(Place).where(Place.place_type.in_(list(_TYPE_ORDER)))):
        if place.destination is not None:
            key = eurostat_geo_code(place.destination.country_code)
            out.setdefault(key, []).append(place)
    return out


def places_for(places: dict[str, list[Place]], snapshot: Snapshot) -> list[Place]:
    return places.get(eurostat_geo_code(snapshot.country_code), [])


def match_by_name(snapshot: Snapshot, places: list[Place]) -> Place | None:
    named = [p for p in places if slug(p.name) == snapshot.city_slug]
    return min(named, key=lambda p: (_TYPE_ORDER[p.place_type], p.id), default=None)


def match_by_location(aggregate: Aggregate, places: list[Place]) -> Place | None:
    """Nearest destination or city to the listings' median point, within 25 km."""
    if aggregate.latitude is None or aggregate.longitude is None:
        return None
    near = [
        (distance, p)
        for p in places
        if p.place_type in ("destination", "city")
        and p.latitude is not None
        and p.longitude is not None
        and (distance := _km(aggregate.latitude, aggregate.longitude, p.latitude, p.longitude))
        <= MAX_MATCH_KM
    ]
    return min(
        near, key=lambda item: (item[0], _TYPE_ORDER[item[1].place_type]), default=(0, None)
    )[1]


def observed_at(snapshot: Snapshot) -> datetime:
    d = snapshot.snapshot_date
    return datetime(d.year, d.month, d.day, tzinfo=UTC)


def already_stored(db: Session, snapshot: Snapshot) -> bool:
    """True once any place holds this snapshot (its URL is the source_url),
    so areas matched by location are not downloaded again either."""
    return (
        db.scalar(
            select(Signal.id).where(
                Signal.signal_type == LISTINGS_SIGNAL,
                Signal.source == SOURCE_NAME,
                Signal.source_url == snapshot.url,
            )
        )
        is not None
    )


def signal_values(snapshot: Snapshot, aggregate: Aggregate) -> list[tuple[str, float, str]]:
    """(signal_type, value, unit) for one snapshot."""
    values = [
        (LISTINGS_SIGNAL, aggregate.listings, "listings"),
        ("str_active_listings", aggregate.active_listings, "listings"),
        ("str_entire_home_share", round(aggregate.entire_home_share, 4), "share"),
        ("str_multi_listing_host_share", round(aggregate.multi_listing_host_share, 4), "share"),
        ("str_median_availability_365", aggregate.median_availability_365, "days"),
    ]
    if aggregate.median_price is not None:
        currency = CURRENCIES.get(snapshot.country_code, "EUR")
        values.append(("str_median_price", aggregate.median_price, currency))
    return values


def write_snapshot(
    db: Session,
    place_id: int,
    snapshot: Snapshot,
    aggregate: Aggregate,
    *,
    source_observation_id: int | None,
) -> int:
    rows = [
        {
            "place_id": place_id,
            "signal_type": signal_type,
            "value": value,
            "unit": unit,
            "observed_at": observed_at(snapshot),
            "source": SOURCE_NAME,
            "source_url": snapshot.url,
            "source_observation_id": source_observation_id,
        }
        for signal_type, value, unit in signal_values(snapshot, aggregate)
    ]
    statement = insert(Signal).values(rows)
    db.execute(
        statement.on_conflict_do_update(
            constraint="uq_signals_place_type_observed_source",
            set_={
                "value": statement.excluded.value,
                "source_observation_id": statement.excluded.source_observation_id,
            },
        )
    )
    if aggregate.by_room_type:
        breakdowns = [
            {
                "place_id": place_id,
                "signal_type": LISTINGS_SIGNAL,
                "observed_at": observed_at(snapshot),
                "dimension": "room_type",
                "key": room_type,
                "value": count,
                "source": SOURCE_NAME,
            }
            for room_type, count in aggregate.by_room_type.items()
        ]
        statement = insert(SignalBreakdown).values(breakdowns)
        db.execute(
            statement.on_conflict_do_update(
                constraint="uq_signal_breakdowns_place_type_observed_dimension_key",
                set_={"value": statement.excluded.value},
            )
        )
    return len(rows)
