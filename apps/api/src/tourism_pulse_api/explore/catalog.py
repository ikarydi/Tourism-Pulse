"""The metric catalog - every number a user can chart, and how to get it.

Queries may only name metrics listed here (see query.py), so user input
never becomes SQL, and an LLM translating a question into a chart can
only pick from this list (see ask.py). Each metric knows its unit, its
native time grain and how to aggregate it into a coarser bucket.
"""

from dataclasses import asdict, dataclass

from sqlalchemy.orm import Session

from tourism_pulse_api.db.models import Signal

# Metric kinds, each answered by one query shape in query.py.
SNAPSHOT = "snapshot"  # pulse_snapshots column
SIGNAL = "signal"  # signals.value for one signal_type
INDICATOR = "indicator"  # regional_indicators via the place's NUTS 3/2 region
POPULATION = "population"  # place_demographics
COUNT = "count"  # rows in events / news_articles / video_items
STATIC = "static"  # one current value per place, no time axis


@dataclass(frozen=True)
class Metric:
    id: str
    label: str
    group: str
    unit: str
    grain: str  # native grain: "day" | "month" | "year" | "static"
    aggregation: str  # how to fold into a coarser bucket: "avg" | "sum"
    description: str
    kind: str
    source: str
    key: str  # column / signal_type / indicator / table, per kind

    def public(self) -> dict:
        data = asdict(self)
        data.pop("kind")
        data.pop("key")
        return data


_PULSE = "Tourism Pulse"
_OFFICIAL = "Official statistics"
_OBSERVATORY = "Pressure observatory"
_LIVE = "Live signals"
_SUPPLY = "Supply"
_MEDIA = "Media & events"
_ATTENTION = "Online attention"
_CULTURE = "Culture"
_INBOUND = "Inbound travel"
_ECONOMY = "Economy"

_STATIC_METRICS: list[Metric] = [
    *(
        Metric(
            id=f"pulse.{column}",
            label=label,
            group=_PULSE,
            unit="score (0-100)",
            grain="day",
            aggregation="avg",
            description=description,
            kind=SNAPSHOT,
            source="Tourism Pulse",
            key=column,
        )
        for column, label, description in (
            ("pulse", "Pulse score", "Overall Tourism Pulse composite, 0-100."),
            ("demand", "Demand", "Pulse demand dimension, 0-100."),
            ("capacity", "Capacity", "Pulse capacity dimension, 0-100."),
            ("events", "Events", "Pulse events dimension, 0-100."),
            ("environment", "Environment", "Pulse environment dimension, 0-100."),
            ("risk", "Risk", "Pulse risk dimension, 0-100 (higher = safer)."),
            ("economic", "Economic", "Pulse economic dimension, 0-100."),
            ("confidence_score", "Pulse confidence", "Confidence in the Pulse reading, 0-100."),
        )
    ),
    *(
        Metric(
            id=f"observatory.{indicator}",
            label=label,
            group=_OBSERVATORY,
            unit=unit,
            grain="year",
            aggregation="avg",
            description=description,
            kind=INDICATOR,
            source="Eurostat",
            key=indicator,
        )
        for indicator, label, unit, description in (
            (
                "tourism_intensity",
                "Tourism intensity",
                "nights per 1,000 residents",
                "Nights spent per 1,000 residents, for the place's NUTS 3 region (else NUTS 2).",
            ),
            (
                "tourism_density",
                "Tourism density",
                "nights per km²",
                "Nights spent per km² of the place's region.",
            ),
            (
                "seasonality_peak_share",
                "Peak-month concentration",
                "share of annual nights",
                "Share of the year's nights in its busiest month (even spread = 0.083).",
            ),
            (
                "str_share",
                "Short-term rental share",
                "share of nights",
                "Platform-booked nights as a share of platform plus official nights.",
            ),
        )
    ),
    *(
        Metric(
            id=f"observatory.{indicator}",
            label=label,
            group=_ECONOMY,
            unit="share",
            grain="year",
            aggregation="avg",
            description=description,
            kind=INDICATOR,
            source="Eurostat",
            key=indicator,
        )
        for indicator, label, description in (
            (
                "gva_share_g_i",
                "Output in trade, transport and hospitality",
                "Share of the region's gross value added in trade, transport, accommodation "
                "and food service (NACE G-I), for the place's NUTS 3 region (else NUTS 2). "
                "Broader than tourism.",
            ),
            (
                "employment_share_g_i",
                "Jobs in trade, transport and hospitality",
                "Share of employed residents working in the same sectors (NUTS 2 at the finest).",
            ),
        )
    ),
    Metric(
        id="observatory.pressure_score",
        label="Tourism pressure score",
        group=_OBSERVATORY,
        unit="score (0-100)",
        grain="static",
        aggregation="avg",
        description="Current pressure score: mean European percentile of the four indicators.",
        kind=STATIC,
        source="Eurostat",
        key="pressure_score",
    ),
    Metric(
        id="population",
        label="Population",
        group=_OFFICIAL,
        unit="residents",
        grain="year",
        aggregation="avg",
        description="Residents on 1 January.",
        kind=POPULATION,
        source="Eurostat",
        key="population",
    ),
    *(
        Metric(
            id=f"count.{table}",
            label=label,
            group=_MEDIA,
            unit="count",
            grain="day",
            aggregation="sum",
            description=description,
            kind=COUNT,
            source=source,
            key=table,
        )
        for table, label, source, description in (
            ("events", "Events", "Ticketmaster", "Number of events starting in the period."),
            ("news_articles", "News articles", "GDELT", "Articles published in the period."),
            ("video_items", "Videos", "YouTube", "Videos published in the period."),
        )
    ),
]

# signal_type -> (label, group, unit, grain, aggregation, description).
# Units are normalised in query.py (e.g. KSH thousand_nights -> nights).
_SIGNALS: dict[str, tuple[str, str, str, str, str, str]] = {
    "tourism_nights": (
        "Tourism nights",
        _OFFICIAL,
        "nights",
        "month",
        "sum",
        "Nights spent at tourist accommodation (Eurostat, KSH).",
    ),
    "occupancy_rate": (
        "Bed occupancy",
        _OFFICIAL,
        "percent",
        "month",
        "avg",
        "Net occupancy rate of bed places.",
    ),
    "tourist_arrivals": (
        "Tourist arrivals",
        _OFFICIAL,
        "arrivals",
        "month",
        "sum",
        "Arrivals at tourist accommodation.",
    ),
    "tourism_turnover_growth": (
        "Accommodation turnover growth",
        _OFFICIAL,
        "% year over year",
        "year",
        "avg",
        "Accommodation-sector net turnover, change on the previous year.",
    ),
    "visitor_pressure": (
        "Nights per resident",
        _OFFICIAL,
        "nights per resident",
        "month",
        "avg",
        "Tourism nights divided by resident population.",
    ),
    "accommodation_capacity": (
        "Bed places (monthly)",
        _SUPPLY,
        "bed places",
        "month",
        "avg",
        "Bed places at tourist accommodation.",
    ),
    "str_listings": (
        "Short-term rentals",
        _SUPPLY,
        "listings",
        "month",
        "avg",
        "Airbnb listings in the area at the snapshot date, with a breakdown by room type. "
        "Source: Inside Airbnb (CC BY 4.0).",
    ),
    "str_active_listings": (
        "Active short-term rentals",
        _SUPPLY,
        "listings",
        "month",
        "avg",
        "Airbnb listings with at least one review in the last 12 months. "
        "Source: Inside Airbnb (CC BY 4.0).",
    ),
    "str_entire_home_share": (
        "Entire-home share",
        _SUPPLY,
        "share",
        "month",
        "avg",
        "Share of Airbnb listings that are a whole home or apartment. "
        "Source: Inside Airbnb (CC BY 4.0).",
    ),
    "str_multi_listing_host_share": (
        "Multi-listing host share",
        _SUPPLY,
        "share",
        "month",
        "avg",
        "Share of Airbnb listings whose host has more than one listing. "
        "Source: Inside Airbnb (CC BY 4.0).",
    ),
    "str_median_availability_365": (
        "Short-term rental availability",
        _SUPPLY,
        "days",
        "month",
        "avg",
        "Median days a listing is open for booking over the next year. "
        "Source: Inside Airbnb (CC BY 4.0).",
    ),
    "str_median_price": (
        "Short-term rental median price",
        _SUPPLY,
        "per night",
        "month",
        "avg",
        "Median nightly price of listings that show one, in local currency. "
        "Source: Inside Airbnb (CC BY 4.0).",
    ),
    "accommodation_capacity_annual": (
        "Bed places",
        _SUPPLY,
        "bed places",
        "year",
        "avg",
        "Bed places at tourist accommodation (annual).",
    ),
    "tourism_nights_annual": (
        "Tourism nights (annual)",
        _OFFICIAL,
        "nights",
        "year",
        "sum",
        "Nights spent at tourist accommodation in the year (Eurostat; regions and cities).",
    ),
    "platform_nights_annual": (
        "Platform-booked nights",
        _OFFICIAL,
        "nights",
        "year",
        "sum",
        "Nights booked through Airbnb, Booking.com, Expedia and Tripadvisor (Eurostat).",
    ),
    "nights_per_resident_annual": (
        "Nights per resident (city)",
        _OFFICIAL,
        "nights per resident",
        "year",
        "avg",
        "Tourist nights in the city per resident (Eurostat Urban Audit).",
    ),
    "domestic_nights_annual": (
        "Domestic guest nights",
        _OFFICIAL,
        "nights",
        "year",
        "sum",
        "Nights spent by residents of the same country (Eurostat Urban Audit).",
    ),
    "foreign_nights_annual": (
        "Foreign guest nights",
        _OFFICIAL,
        "nights",
        "year",
        "sum",
        "Nights spent by guests from abroad (Eurostat Urban Audit).",
    ),
    "museum_visitors_annual": (
        "Museum visitors",
        _CULTURE,
        "visitors",
        "year",
        "sum",
        "Museum visits in the city per year (Eurostat Urban Audit).",
    ),
    "wikipedia_views_monthly": (
        "Wikipedia views",
        _ATTENTION,
        "views",
        "month",
        "sum",
        "Monthly views of the place's Wikipedia articles (English and German; Hungarian "
        "areas also Hungarian).",
    ),
    "gdelt_tourism_share": (
        "Tourism news share",
        _ATTENTION,
        "per million articles",
        "month",
        "avg",
        "GDELT articles with a tourism theme that mention the place, per million articles.",
    ),
    "gdelt_tourism_tone": (
        "Tourism news tone",
        _ATTENTION,
        "tone",
        "month",
        "avg",
        "Average tone of those GDELT articles (negative = critical, positive = favourable).",
    ),
    "gdelt_news_tone": (
        "News tone",
        _ATTENTION,
        "tone",
        "month",
        "avg",
        "Average tone of all GDELT articles that mention the place, whatever the topic.",
    ),
    "gdelt_attention_share": (
        "News attention share",
        _ATTENTION,
        "per million articles",
        "month",
        "avg",
        "GDELT articles on any topic that mention the place, per million articles.",
    ),
    "youtube_uploads_monthly": (
        "YouTube uploads",
        _ATTENTION,
        "videos",
        "month",
        "sum",
        'Videos matching "<place> travel" uploaded to YouTube in the month (YouTube\'s '
        "estimate, taken once soon after the month closes).",
    ),
    "reddit_posts_monthly": (
        "Reddit posts",
        _ATTENTION,
        "posts",
        "month",
        "sum",
        "Posts in the place's local subreddits (e.g. r/budapest, r/crete).",
    ),
    "reddit_felt_pressure_share": (
        "Felt pressure (Reddit)",
        _ATTENTION,
        "share",
        "month",
        "avg",
        "Share of local subreddit posts that mention crowding, prices or short-term lets "
        "(fixed lexicon in EN, EL, HU, DE). Context only, not a forecast input.",
    ),
    "bluesky_posts_monthly": (
        "Bluesky posts",
        _ATTENTION,
        "posts",
        "month",
        "sum",
        "Bluesky posts naming the place, with a breakdown by post language.",
    ),
    "bluesky_felt_pressure_share": (
        "Felt pressure (Bluesky)",
        _ATTENTION,
        "share",
        "month",
        "avg",
        "Share of Bluesky posts naming the place that mention crowding, prices or short-term "
        "lets (fixed lexicon in EN, EL, HU, DE). Context only, not a forecast input.",
    ),
    **{
        f"{medium}_{category}_mentions": (
            f"{'News' if medium == 'news' else 'Video'} {category} mentions",
            _ATTENTION,
            "count",
            "day",
            "avg",
            f"{'GDELT articles' if medium == 'news' else 'YouTube videos'} about the place "
            f"classified as {category}.",
        )
        for medium in ("news", "video")
        for category in ("event", "risk", "economic")
    },
    "flight_arrivals": (
        "Flight arrivals",
        _INBOUND,
        "flights",
        "month",
        "sum",
        "IFR flights landing at the place's airports (EUROCONTROL): every airport for a "
        "country, airports with scheduled service within 50 km for a destination, those "
        "inside a region. Airports join the data over time; compare years with the growth "
        "series.",
    ),
    "flight_arrivals_growth": (
        "Flight arrivals growth",
        _INBOUND,
        "% vs a year earlier",
        "month",
        "avg",
        "Change in flight arrivals against the same month a year earlier, over airports "
        "reporting in both months (EUROCONTROL).",
    ),
    **{
        signal_type: (label, _ECONOMY, "balance", "month", "avg", description)
        for signal_type, label, description in (
            (
                "hotel_confidence",
                "Hotel confidence",
                "Accommodation firms' confidence: mean of business and demand over the past "
                "3 months and expected demand (European Commission survey; up minus down, "
                "percentage points).",
            ),
            (
                "hotel_demand_past",
                "Hotel demand, past 3 months",
                "Balance of accommodation firms reporting higher rather than lower demand.",
            ),
            (
                "hotel_demand_expected",
                "Hotel demand expected",
                "Balance of accommodation firms expecting demand to rise over the next 3 months.",
            ),
            (
                "hotel_employment_expected",
                "Hotel hiring expected",
                "Balance of accommodation firms expecting to add staff over the next 3 months.",
            ),
            (
                "hotel_prices_expected",
                "Hotel prices expected",
                "Balance of accommodation firms expecting to raise prices over the next 3 months.",
            ),
            (
                "travel_trade_confidence",
                "Travel trade confidence",
                "Confidence of travel agencies and tour operators (NACE 79).",
            ),
            (
                "travel_trade_demand_expected",
                "Travel trade demand expected",
                "Balance of travel agencies and tour operators expecting demand to rise over "
                "the next 3 months.",
            ),
        )
    },
    **{
        f"price_index_{item}": (
            f"{label} prices",
            _ECONOMY,
            "index (2025 = 100)",
            "month",
            "avg",
            f"Harmonised consumer price index: {what} (Eurostat).",
        )
        for item, label, what in (
            ("all", "Consumer", "all items"),
            ("accommodation", "Accommodation", "accommodation services"),
            ("restaurants", "Restaurant", "restaurants, cafés and similar"),
            ("air_fares", "Air fare", "passenger transport by air"),
        )
    },
    **{
        f"price_change_{item}": (
            f"{label} inflation",
            _ECONOMY,
            "% vs a year earlier",
            "month",
            "avg",
            f"Annual rate of change of the consumer price index for {what} (Eurostat).",
        )
        for item, label, what in (
            ("all", "Consumer", "all items"),
            ("accommodation", "Accommodation", "accommodation services"),
            ("restaurants", "Restaurant", "restaurants, cafés and similar"),
            ("air_fares", "Air fare", "passenger transport by air"),
        )
    },
    "accommodation_turnover_index": (
        "Accommodation turnover",
        _ECONOMY,
        "index (2021 = 100)",
        "month",
        "avg",
        "Net turnover of accommodation businesses (NACE I55), not seasonally adjusted (Eurostat).",
    ),
    "food_service_turnover_index": (
        "Food service turnover",
        _ECONOMY,
        "index (2021 = 100)",
        "month",
        "avg",
        "Net turnover of restaurants and other food service (NACE I56), not seasonally "
        "adjusted (Eurostat).",
    ),
    "hotel_count": (
        "Hotels mapped",
        _SUPPLY,
        "count",
        "day",
        "avg",
        "Hotels in OpenStreetMap around the place.",
    ),
    "restaurant_count": (
        "Restaurants mapped",
        _SUPPLY,
        "count",
        "day",
        "avg",
        "Restaurants in OpenStreetMap around the place.",
    ),
    "weather_comfort": (
        "Weather comfort",
        _LIVE,
        "percent",
        "day",
        "avg",
        "Tourism weather comfort score (Open-Meteo).",
    ),
    "temperature": ("Temperature", _LIVE, "°C", "day", "avg", "Air temperature (Open-Meteo)."),
    "precipitation": ("Precipitation", _LIVE, "mm", "day", "avg", "Precipitation (Open-Meteo)."),
    "humidity": ("Humidity", _LIVE, "percent", "day", "avg", "Relative humidity (Open-Meteo)."),
    "wind_speed": ("Wind speed", _LIVE, "km/h", "day", "avg", "Wind speed (Open-Meteo)."),
    "airport_traffic": (
        "Aircraft nearby",
        _LIVE,
        "count",
        "day",
        "avg",
        "Aircraft in the air near the destination (OpenSky).",
    ),
    "search_interest": (
        "YouTube search results",
        _ATTENTION,
        "count",
        "day",
        "avg",
        "YouTube search results for the place.",
    ),
    "wikipedia_pageviews": (
        "Wikipedia views (30 days)",
        _ATTENTION,
        "views",
        "day",
        "avg",
        "Trailing 30-day Wikipedia pageviews.",
    ),
    "news_mentions": (
        "News mentions",
        _ATTENTION,
        "count",
        "day",
        "avg",
        "GDELT articles matching the place's tourism query.",
    ),
    "disaster_alert_severity": (
        "Disaster alert level",
        _LIVE,
        "alert score",
        "day",
        "avg",
        "Highest current GDACS alert for the country.",
    ),
}


# Stored source keys as readers know them.
_SOURCE_NAMES = {
    "eurostat": "Eurostat",
    "ksh": "KSH",
    "wikipedia": "Wikipedia",
    "gdelt": "GDELT",
    "youtube": "YouTube",
    "gdacs": "GDACS",
    "ticketmaster": "Ticketmaster",
    "open_meteo": "Open-Meteo",
    "openmeteo": "Open-Meteo",
    "open-meteo": "Open-Meteo",
    "opensky": "OpenSky",
    "osm": "OpenStreetMap",
    "google_trends": "Google Trends",
    "eurocontrol": "EUROCONTROL",
    "european_commission": "European Commission",
}


def _source_label(sources: list[str]) -> str:
    names = sorted({_SOURCE_NAMES.get(source, source) for source in sources})
    return " + ".join(names) if names else "signals"


def _signal_metric(signal_type: str, sources: list[str] | None = None) -> Metric:
    label, group, unit, grain, aggregation, description = _SIGNALS.get(
        signal_type,
        (
            signal_type.replace("_", " ").capitalize(),
            _LIVE,
            "value",
            "day",
            "avg",
            f"Signal {signal_type}.",
        ),
    )
    return Metric(
        id=f"signal.{signal_type}",
        label=label,
        group=group,
        unit=unit,
        grain=grain,
        aggregation=aggregation,
        description=description,
        kind=SIGNAL,
        source=_source_label(sources or []),
        key=signal_type,
    )


def build_catalog(db: Session) -> dict[str, Metric]:
    """Every chartable metric: the fixed ones plus a signal metric for each
    signal type actually stored (so the catalog never lists empty data)."""
    catalog = {metric.id: metric for metric in _STATIC_METRICS}
    sources: dict[str, list[str]] = {}
    for signal_type, source in db.query(Signal.signal_type, Signal.source).distinct():
        sources.setdefault(signal_type, []).append(source)
    for signal_type, found in sources.items():
        metric = _signal_metric(signal_type, found)
        catalog[metric.id] = metric
    return dict(sorted(catalog.items(), key=lambda item: (item[1].group, item[1].label)))
