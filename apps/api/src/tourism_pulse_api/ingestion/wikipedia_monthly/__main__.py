"""Load monthly Wikipedia pageviews for every place: countries, curated
destinations, NUTS regions and areas, and cities.

python -m tourism_pulse_api.ingestion.wikipedia_monthly
python -m tourism_pulse_api.ingestion.wikipedia_monthly --dry-run
python -m tourism_pulse_api.ingestion.wikipedia_monthly --cache-dir PATH

The total (`wikipedia_views_monthly`) is the English and German articles
(Hungarian too for KSH tourism areas), as used since the nowcast research.
Views per language edition - the market languages in articles.py plus the
place's own - go to signal_breakdowns under the same signal type, as a read
on which source markets are looking. Curated towns and sights inside a
destination (DESTINATION_SUB_ARTICLES, e.g. Chania or Knossos for Crete) go
to signal_breakdowns too, under dimension "article", and leave the total as is.

Cities, regions and areas are matched by name and kept only when the
English article's coordinates lie near the place (30 km for a city, 80 for
an area, 200 for a region); the rest are listed as skipped. With every
place type the first run of a month fetches tens of thousands of articles
and takes hours; `--place-types country,destination` keeps it to the
original set of about 2,000. Each answer is cached on disk for the
run month, so an interrupted run resumes where it stopped and the weekly
scheduled runs only fetch again once a new month has closed.
"""

import argparse
import hashlib
import itertools
import json
import math
import shutil
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime
from pathlib import Path

from sqlalchemy.dialects.postgresql import insert

from tourism_pulse_api.db.models import Place, Signal, SignalBreakdown
from tourism_pulse_api.db.session import SessionLocal
from tourism_pulse_api.ingestion.raw_archive import archive_raw_observation
from tourism_pulse_api.ingestion.wikipedia_monthly.articles import (
    DESTINATION_SUB_ARTICLES,
    DESTINATION_TITLES,
    KSH_AREA_ARTICLES,
    LOCAL_LANGUAGES,
    MARKET_LANGUAGES,
    USER_AGENT,
    Article,
    resolve_titles,
    resolve_titles_with_coordinates,
)

SOURCE_NAME = "wikipedia"
SIGNAL_TYPE = "wikipedia_views_monthly"
PAGEVIEWS_URL = (
    "https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/"
    "{language}.wikipedia/all-access/user/{title}/monthly/2015070100/{end}"
)
DEFAULT_CACHE_DIR = Path("data/wikipedia_monthly_cache")


def _monthly_views(article: Article, end: str) -> dict[str, int]:
    url = PAGEVIEWS_URL.format(
        language=article.language,
        title=urllib.parse.quote(article.title.replace(" ", "_"), safe=""),
        end=end,
    )
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    for attempt in range(8):
        try:
            with urllib.request.urlopen(request, timeout=60) as response:  # noqa: S310
                items = json.load(response)["items"]
            return {item["timestamp"][:6]: int(item["views"]) for item in items}
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                return {}
            if exc.code != 429 or attempt == 7:
                raise
            # Throttled: wait as long as the server asks, else back off for
            # up to two minutes.
            retry_after = exc.headers.get("Retry-After", "")
            wait = int(retry_after) if retry_after.isdigit() else 5 * 2**attempt
            time.sleep(min(120, wait))
    return {}


def _cache_path(cache_dir: Path, article: Article, end: str) -> Path:
    key = hashlib.sha1(f"{article.language}:{article.title}".encode()).hexdigest()[:20]
    return cache_dir / end[:6] / f"{article.language}_{key}.json"


def _prune_cache(cache_dir: Path, end: str) -> None:
    """Drop earlier run months: their answers stop a month short."""
    if cache_dir.is_dir():
        for folder in cache_dir.iterdir():
            if folder.is_dir() and folder.name != end[:6]:
                shutil.rmtree(folder)


def _cached_views(article: Article, end: str, cache_dir: Path) -> tuple[dict[str, int], bool]:
    """Views for `article`, from this run month's cache when present.
    Returns (views, fetched): fetched is False on a cache hit."""
    path = _cache_path(cache_dir, article, end)
    if path.exists():
        return json.loads(path.read_text())["views"], False
    views = _monthly_views(article, end)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(
        json.dumps({"language": article.language, "title": article.title, "views": views})
    )
    temporary.replace(path)
    return views, True


def _country_code(place: Place) -> str | None:
    return place.destination.country_code if place.destination else None


def _articles_for(
    places: list[Place],
) -> tuple[dict[int, list[Article]], dict[int, list[Article]], list[str]]:
    """Per place: the articles summed into the total, the articles per
    language edition for the breakdown, and names with no usable article."""
    totals: dict[int, list[Article]] = {}
    editions: dict[int, list[Article]] = {}
    unresolved: list[str] = []
    to_resolve: dict[int, str] = {}
    located: dict[int, str] = {}
    for place in places:
        if place.name in KSH_AREA_ARTICLES:
            ksh = [
                Article(language, title)
                for language, titles in KSH_AREA_ARTICLES[place.name].items()
                for title in titles
            ]
            totals[place.id] = ksh
            editions[place.id] = ksh
        elif place.place_type == "destination":
            to_resolve[place.id] = DESTINATION_TITLES.get(place.name, place.name)
        elif place.place_type == "country":
            to_resolve[place.id] = place.name
        else:
            located[place.id] = place.name
    resolved = resolve_titles(sorted(set(to_resolve.values())))
    by_id = {place.id: place for place in places}
    # Cities, regions and areas: names like "Centre" or "Georgia" can land on
    # the wrong article, so the article must sit near the place.
    if located:
        found, coordinates = resolve_titles_with_coordinates(sorted(set(located.values())))
        for place_id, name in located.items():
            if _near(by_id[place_id], coordinates.get(name)):
                to_resolve[place_id] = name
                resolved[name] = found.get(name)
            else:
                unresolved.append(by_id[place_id].name)
    for place_id, name in to_resolve.items():
        titles = resolved.get(name)
        if titles is None:
            unresolved.append(by_id[place_id].name)
            continue
        totals[place_id] = [Article("en", titles["en"])] + (
            [Article("de", titles["de"])] if "de" in titles else []
        )
        local = LOCAL_LANGUAGES.get(_country_code(by_id[place_id]) or "")
        languages = list(MARKET_LANGUAGES)
        if local and local not in languages:
            languages.append(local)
        editions[place_id] = [
            Article(language, titles[language]) for language in languages if language in titles
        ]
    return totals, editions, unresolved


# How far an article's coordinates may sit from the place: a city's article
# points at its centre, a region's at somewhere inside it.
MAX_ARTICLE_KM = {"city": 30.0, "area": 80.0, "region": 200.0}
PLACE_TYPES = ("country", "destination", "region", "area", "city")


def _km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * 6371.0 * math.asin(math.sqrt(a))


def _near(place: Place, point: tuple[float, float] | None) -> bool:
    """True when the article's coordinates are within reach of the place.
    A place or article without coordinates is not trusted."""
    if point is None or place.latitude is None or place.longitude is None:
        return False
    limit = MAX_ARTICLE_KM.get(place.place_type, 30.0)
    return _km(place.latitude, place.longitude, *point) <= limit


def _sub_articles_for(places: list[Place]) -> dict[int, dict[str, list[Article]]]:
    """Per destination with curated towns and sights: English title -> the
    English and German articles summed for it (the same rule as the total).
    Titles with no unambiguous article are left out."""
    wanted = {
        place.id: DESTINATION_SUB_ARTICLES[place.name]
        for place in places
        if place.place_type == "destination" and place.name in DESTINATION_SUB_ARTICLES
    }
    if not wanted:
        return {}
    resolved = resolve_titles(sorted({title for titles in wanted.values() for title in titles}))
    out: dict[int, dict[str, list[Article]]] = {}
    for place_id, titles in wanted.items():
        parts: dict[str, list[Article]] = {}
        for title in titles:
            found = resolved.get(title)
            if found is None:
                continue
            parts[title] = [Article("en", found["en"])] + (
                [Article("de", found["de"])] if "de" in found else []
            )
        out[place_id] = parts
    return out


def _month_end(month: str) -> datetime:
    year, number = int(month[:4]), int(month[4:6])
    next_month = date(year + (number == 12), number % 12 + 1, 1)
    last_day = date.fromordinal(next_month.toordinal() - 1)
    return datetime(last_day.year, last_day.month, last_day.day, tzinfo=UTC)


def _summed(
    items: list[Article], fetched: dict[Article, dict[str, int]], current_month: str
) -> dict[str, int]:
    """month -> views over `items`, for months every item reports and
    never the current, incomplete month."""
    months: dict[str, list[int]] = defaultdict(list)
    for article in items:
        for month, views in fetched.get(article, {}).items():
            months[month].append(views)
    return {
        month: sum(values)
        for month, values in months.items()
        if len(values) == len(items) and month < current_month
    }


def run(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m tourism_pulse_api.ingestion.wikipedia_monthly")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--cache-dir", type=Path, default=DEFAULT_CACHE_DIR)
    parser.add_argument(
        "--place-types",
        default=",".join(PLACE_TYPES),
        help="Comma-separated place types to load (default: all of %(default)s).",
    )
    args = parser.parse_args(argv)

    today = date.today()
    end = f"{today:%Y%m}0100"  # exclusive of the current, incomplete month
    current_month = f"{today:%Y%m}"

    db = SessionLocal()
    try:
        place_types = [t.strip() for t in args.place_types.split(",") if t.strip()]
        places = db.query(Place).filter(Place.place_type.in_(place_types)).all()
        totals, editions, unresolved = _articles_for(places)
        sub_articles = _sub_articles_for(places)
        # End the read transaction before the long fetch: an open one holds
        # locks that block migrations for the whole run.
        db.commit()
        if unresolved:
            print(
                f"[SKIPPED] no unambiguous article: {', '.join(sorted(unresolved))}",
                file=sys.stderr,
            )
        if args.dry_run:
            for place in places:
                if place.id in totals:
                    titles = ", ".join(f"{a.language}:{a.title}" for a in totals[place.id])
                    languages = ", ".join(a.language for a in editions.get(place.id, []))
                    print(f"[DRY RUN] {place.name}: {titles} | editions: {languages}")
                if place.id in sub_articles:
                    print(f"    towns and sights: {', '.join(sub_articles[place.id])}")
            return 0

        unique = sorted(
            {
                a
                for items in [
                    *totals.values(),
                    *editions.values(),
                    *(items for parts in sub_articles.values() for items in parts.values()),
                ]
                for a in items
            },
            key=str,
        )

        _prune_cache(args.cache_dir, end)
        print(f"{len(unique)} articles for {len(totals)} places", flush=True)
        progress = itertools.count(1)  # next() is atomic across threads

        def fetch(article: Article) -> tuple[Article, dict[str, int]]:
            views, from_network = _cached_views(article, end, args.cache_dir)
            if from_network:
                time.sleep(0.5)  # about four requests a second in all: polite to Wikimedia
            done = next(progress)
            if done % 200 == 0 or done == len(unique):
                print(f"    {done}/{len(unique)} articles", flush=True)
            return article, views

        with ThreadPoolExecutor(max_workers=2) as pool:
            fetched: dict[Article, dict[str, int]] = dict(pool.map(fetch, unique))

        observation = archive_raw_observation(
            db,
            source_name=SOURCE_NAME,
            dataset="wikipedia_views_monthly",
            raw_payload=json.dumps(
                {f"{a.language}:{a.title}": views for a, views in fetched.items()},
                ensure_ascii=False,
            ),
            content_type="application/json",
            source_url=PAGEVIEWS_URL,
        )

        rows = [
            {
                "place_id": place_id,
                "signal_type": SIGNAL_TYPE,
                "value": views,
                "unit": "views",
                "observed_at": _month_end(month),
                "source": SOURCE_NAME,
                "source_url": "https://wikimedia.org/api/rest_v1/metrics/pageviews",
                "source_observation_id": observation.id,
            }
            for place_id, items in totals.items()
            for month, views in _summed(items, fetched, current_month).items()
        ]
        breakdowns = []
        for place_id, items in editions.items():
            by_language: dict[str, list[Article]] = defaultdict(list)
            for article in items:
                by_language[article.language].append(article)
            for language, language_items in by_language.items():
                for month, views in _summed(language_items, fetched, current_month).items():
                    breakdowns.append(
                        {
                            "place_id": place_id,
                            "signal_type": SIGNAL_TYPE,
                            "observed_at": _month_end(month),
                            "dimension": "language",
                            "key": language,
                            "value": views,
                            "source": SOURCE_NAME,
                        }
                    )
        for place_id, parts in sub_articles.items():
            for title, items in parts.items():
                for month, views in _summed(items, fetched, current_month).items():
                    breakdowns.append(
                        {
                            "place_id": place_id,
                            "signal_type": SIGNAL_TYPE,
                            "observed_at": _month_end(month),
                            "dimension": "article",
                            "key": title,
                            "value": views,
                            "source": SOURCE_NAME,
                        }
                    )
        for start in range(0, len(rows), 1000):
            statement = insert(Signal).values(rows[start : start + 1000])
            statement = statement.on_conflict_do_update(
                constraint="uq_signals_place_type_observed_source",
                set_={
                    "value": statement.excluded.value,
                    "source_observation_id": statement.excluded.source_observation_id,
                },
            )
            db.execute(statement)
        for start in range(0, len(breakdowns), 1000):
            statement = insert(SignalBreakdown).values(breakdowns[start : start + 1000])
            statement = statement.on_conflict_do_update(
                constraint="uq_signal_breakdowns_place_type_observed_dimension_key",
                set_={"value": statement.excluded.value},
            )
            db.execute(statement)
        db.commit()
        print(f"[INGESTED] {len(rows)} monthly values for {len(totals)} places")
        print(f"    and {len(breakdowns)} breakdown values, from {len(fetched)} articles")
    finally:
        db.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(run())
