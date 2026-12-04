"""Inside Airbnb: index parsing, aggregates, place matching, and a full run
against the test database with the network replaced by fixtures."""

from datetime import date
from pathlib import Path

import pytest
from tourism_pulse_api.db.models import Destination, Place, Signal, SignalBreakdown
from tourism_pulse_api.db.models.source_observation import SourceObservation
from tourism_pulse_api.db.session import SessionLocal
from tourism_pulse_api.ingestion.inside_airbnb import __main__ as iab_main
from tourism_pulse_api.ingestion.inside_airbnb.parser import (
    FormatChangedError,
    parse_index,
    parse_listings,
)
from tourism_pulse_api.ingestion.inside_airbnb.service import match_by_location, match_by_name
from tourism_pulse_api.scheduler import jobs

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
INDEX = (FIXTURES / "inside_airbnb_index_sample.html").read_text(encoding="utf-8")
LISTINGS = (FIXTURES / "inside_airbnb_listings_sample.csv").read_text(encoding="utf-8")
ATHENS_LISTINGS = (
    "id,name,host_id,host_name,neighbourhood_group,neighbourhood,latitude,longitude,"
    "room_type,price,minimum_nights,number_of_reviews,last_review,reviews_per_month,"
    "calculated_host_listings_count,availability_365,number_of_reviews_ltm,license\n"
    "9,Flat,8,Kostas,,Plaka,37.9715,23.7300,Entire home/apt,90,1,5,,,1,100,2,\n"
)


def test_index_keeps_eu_summary_files_once_each() -> None:
    snapshots = parse_index(INDEX)

    # The detailed .gz file, the duplicate link and New York are left out.
    assert [(s.key, s.snapshot_date) for s in snapshots] == [
        ("greece/crete/crete", date(2026, 6, 28)),
        ("greece/attica/athens", date(2026, 9, 22)),
        ("greece/crete/crete", date(2026, 9, 25)),
    ]
    assert {s.country_code for s in snapshots} == {"GR"}


def test_listings_reduce_to_aggregates() -> None:
    aggregate = parse_listings(LISTINGS)

    assert aggregate is not None
    assert aggregate.listings == 4
    assert aggregate.entire_home_share == 0.75
    assert aggregate.multi_listing_host_share == 0.5
    assert aggregate.active_listings == 2
    assert aggregate.median_availability_365 == 250
    assert aggregate.median_price == 80.0  # 3 of 4 listings show a price
    assert aggregate.by_room_type == {"Entire home/apt": 3, "Private room": 1}


def test_median_price_needs_most_listings_to_show_one() -> None:
    without_prices = LISTINGS.replace(",120.0,", ",,").replace(",55.0,", ",,")

    assert parse_listings(without_prices).median_price is None


def test_a_missing_column_is_a_format_change() -> None:
    with pytest.raises(FormatChangedError):
        parse_listings(LISTINGS.replace("availability_365", "availability"))


def test_matching_prefers_the_curated_name_then_the_nearest_place() -> None:
    crete_destination = Place(id=1, name="Crete", place_type="destination")
    crete_region = Place(id=2, name="Crete", place_type="region")
    athens = Place(id=3, name="Athína", place_type="city", latitude=37.98, longitude=23.73)
    far = Place(id=4, name="Patra", place_type="city", latitude=38.25, longitude=21.73)
    crete, athens_snapshot = parse_index(INDEX)[2], parse_index(INDEX)[1]

    assert match_by_name(crete, [crete_region, crete_destination]) is crete_destination
    assert match_by_name(athens_snapshot, [athens, far]) is None
    assert match_by_location(parse_listings(ATHENS_LISTINGS), [athens, far]) is athens
    assert match_by_location(parse_listings(LISTINGS), [athens, far]) is None


@pytest.fixture()
def db_session():
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


def test_run_stores_aggregates_only_and_skips_stored_snapshots(db_session, monkeypatch) -> None:
    greece = Destination(country_code="EL", name="IAB Test Greece")
    db_session.add(greece)
    db_session.commit()
    crete = Place(destination_id=greece.id, name="Crete", place_type="destination")
    athens = Place(
        destination_id=greece.id, name="Athína", place_type="city", latitude=37.98, longitude=23.73
    )
    db_session.add_all([crete, athens])
    db_session.commit()

    downloads: list[str] = []

    def fake_listings(url: str) -> str:
        downloads.append(url)
        return ATHENS_LISTINGS if "/athens/" in url else LISTINGS

    monkeypatch.setattr(iab_main, "fetch_index", lambda: INDEX)
    monkeypatch.setattr(iab_main, "fetch_listings", fake_listings)

    assert iab_main.run(["--country", "GR"]) == 0
    assert len(downloads) == 3
    assert iab_main.run([]) == 0
    assert len(downloads) == 3  # every snapshot was stored: nothing fetched again

    rows = (
        db_session.query(Signal)
        .filter(Signal.place_id == crete.id, Signal.signal_type == "str_listings")
        .all()
    )
    assert sorted((f"{r.observed_at:%Y-%m-%d}", float(r.value)) for r in rows) == [
        ("2026-06-28", 4.0),
        ("2026-09-25", 4.0),
    ]
    price = (
        db_session.query(Signal)
        .filter(Signal.place_id == crete.id, Signal.signal_type == "str_median_price")
        .first()
    )
    assert (float(price.value), price.unit) == (80.0, "EUR")
    assert (
        db_session.query(Signal)
        .filter(Signal.place_id == athens.id, Signal.signal_type == "str_listings")
        .count()
        == 1
    )
    room_types = (
        db_session.query(SignalBreakdown)
        .filter(SignalBreakdown.place_id == crete.id, SignalBreakdown.dimension == "room_type")
        .all()
    )
    assert {r.key for r in room_types} == {"Entire home/apt", "Private room"}

    # Nothing personal is archived: no host names, no listing names.
    archived = " ".join(
        o.raw_payload
        for o in db_session.query(SourceObservation).filter(
            SourceObservation.dataset == "inside_airbnb_snapshot"
        )
    )
    for personal in ("Maria", "Nikos", "Eleni", "Kostas", "Sea view flat"):
        assert personal not in archived


def test_scheduler_runs_inside_airbnb_weekly() -> None:
    adapter = next(a for a in jobs.SCHEDULED_ADAPTERS if a.name == "inside_airbnb")
    assert adapter.interval_minutes == 7 * 24 * 60
