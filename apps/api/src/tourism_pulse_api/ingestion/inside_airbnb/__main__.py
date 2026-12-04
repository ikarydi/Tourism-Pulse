"""Load Inside Airbnb snapshots for every EU area it publishes.

python -m tourism_pulse_api.ingestion.inside_airbnb
python -m tourism_pulse_api.ingestion.inside_airbnb --dry-run
python -m tourism_pulse_api.ingestion.inside_airbnb --country GR

Each area is attached to the place with the same name in the same country
(curated destination first), else to the nearest destination or city within
25 km of its listings. Areas with no match are listed and skipped. A
snapshot already stored is not downloaded again.
"""

import argparse
import json
import sys

from tourism_pulse_api.db.session import SessionLocal
from tourism_pulse_api.ingestion.eurostat.parser import eurostat_geo_code
from tourism_pulse_api.ingestion.inside_airbnb.client import fetch_index, fetch_listings
from tourism_pulse_api.ingestion.inside_airbnb.parser import parse_index, parse_listings
from tourism_pulse_api.ingestion.inside_airbnb.service import (
    SOURCE_NAME,
    SOURCE_URL,
    already_stored,
    country_places,
    match_by_location,
    match_by_name,
    places_for,
    write_snapshot,
)
from tourism_pulse_api.ingestion.raw_archive import archive_raw_observation


def run(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m tourism_pulse_api.ingestion.inside_airbnb")
    parser.add_argument("--dry-run", action="store_true", help="List areas and matches only.")
    parser.add_argument("--country", action="append", help="ISO code, e.g. GR. Repeatable.")
    args = parser.parse_args(argv)

    snapshots = parse_index(fetch_index())
    if args.country:
        wanted = {eurostat_geo_code(code) for code in args.country}
        snapshots = [s for s in snapshots if eurostat_geo_code(s.country_code) in wanted]
    print(f"{len(snapshots)} EU snapshots listed", flush=True)

    db = SessionLocal()
    try:
        places = country_places(db)
        unmatched: set[str] = set()
        written = 0
        for snapshot in snapshots:
            candidates = places_for(places, snapshot)
            place = match_by_name(snapshot, candidates)
            if args.dry_run:
                target = place.name if place else "(match by location after download)"
                print(f"[DRY RUN] {snapshot.key} {snapshot.snapshot_date} -> {target}")
                continue
            if already_stored(db, snapshot):
                continue
            aggregate = parse_listings(fetch_listings(snapshot.url))
            if aggregate is None:
                continue
            place = place or match_by_location(aggregate, candidates)
            if place is None:
                unmatched.add(snapshot.key)
                continue
            observation = archive_raw_observation(
                db,
                source_name=SOURCE_NAME,
                dataset="inside_airbnb_snapshot",
                # Aggregates only: the raw file holds host names and ids.
                raw_payload=json.dumps(
                    {
                        "area": snapshot.key,
                        "snapshot_date": snapshot.snapshot_date.isoformat(),
                        "url": snapshot.url,
                        "aggregate": aggregate.__dict__,
                    }
                ),
                content_type="application/json",
                place_id=place.id,
                source_url=snapshot.url,
            )
            written += write_snapshot(
                db, place.id, snapshot, aggregate, source_observation_id=observation.id
            )
            db.commit()
            print(f"[INGESTED] {snapshot.key} {snapshot.snapshot_date} -> {place.name}", flush=True)
        if unmatched:
            print(f"[SKIPPED] no matching place: {', '.join(sorted(unmatched))}", file=sys.stderr)
        if not args.dry_run:
            print(
                f"[DONE] {written} values written. Credit: Inside Airbnb ({SOURCE_URL}), CC BY 4.0"
            )
    finally:
        db.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(run())
