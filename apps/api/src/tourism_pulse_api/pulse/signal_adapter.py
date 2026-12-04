from tourism_pulse_api.db.models.signal import Signal
from tourism_pulse_api.pulse.engine import SignalInput

DIMENSION_MAP: dict[str, str] = {
    "demand": "demand",
    "capacity": "capacity",
    "event": "events",
    "events": "events",
    "environment": "environment",
    "occupancy": "demand",
    "hotel_occupancy": "demand",
    "sentiment": "demand",
    "weather_comfort": "environment",
    "tourism_nights": "demand",
    "accommodation_capacity": "capacity",
    "accommodation_capacity_annual": "capacity",
    "occupancy_rate": "demand",
    "hotel_count": "capacity",
    "restaurant_count": "capacity",
    # YouTube search-result counts - grouped with demand alongside
    # sentiment/occupancy/tourism_nights as another piece of demand-side
    # evidence (spec section 6.3 lists search_interest explicitly).
    "search_interest": "demand",
    # GDELT news coverage volume and tone - see pulse.news_mentions /
    # pulse.news_sentiment. Grouped with demand for the same reason as
    # search_interest above.
    "news_mentions": "demand",
    "news_sentiment": "demand",
    # OpenSky airborne-aircraft count near a destination - a live proxy
    # for transport activity (spec 6.3's airport_arrivals in spirit, not
    # literally a per-period arrivals count - see pulse.airport_traffic).
    "airport_traffic": "demand",
    # Wikipedia 30-day pageview total - a second, independent attention
    # signal alongside search_interest. See pulse.wikipedia_interest for
    # why it's a distinct signal_type rather than reusing search_interest.
    "wikipedia_pageviews": "demand",
    # GDACS current highest disaster-alert score for a place's country -
    # the first signal to feed the `risk` dimension. See
    # pulse.disaster_risk for its (inverted-polarity) normalizer.
    "disaster_alert_severity": "risk",
    # OpenAQ nearest-station PM2.5 reading - fills the spec's Environment
    # source category alongside weather_comfort. See pulse.air_quality
    # for its (inverted-polarity) normalizer.
    "air_quality_pm25": "environment",
    # Eurostat accommodation-sector (NACE I55) net turnover growth - the
    # first signal to feed the `economic` dimension.
    "tourism_turnover_growth": "economic",
    # Derived: tourism_nights ÷ population (see ingestion.eurostat.service).
    # Feeds the separate tourism-pressure index, not the Pulse composite -
    # see pulse.engine.PRESSURE_DIMENSION.
    "visitor_pressure": "pressure",
    # Per-category GDELT article counts (classification.item_classifier
    # tagging each article's title) - see ingestion.gdelt.service.
    "news_event_mentions": "events",
    "news_risk_mentions": "risk",
    "news_economic_mentions": "economic",
    # Per-category YouTube search-result counts - see
    # ingestion.youtube.service.
    "video_event_mentions": "events",
    "video_risk_mentions": "risk",
    "video_economic_mentions": "economic",
}

# Social-media signals stay context only until Gate 4 is scored (around
# Mar 2028; see research/gate4/PREREGISTRATION.md). They are stored, shown
# and queryable, but never feed a Pulse dimension. YouTube's totalResults
# is also capped at 1,000,000, so search_interest saturates at the cap.
CONTEXT_ONLY_SIGNAL_TYPES: frozenset[str] = frozenset(
    {
        "search_interest",
        "video_event_mentions",
        "video_risk_mentions",
        "video_economic_mentions",
    }
)


def signal_to_input(
    signal: Signal,
    *,
    normalized_value: float,
    age_hours: float,
    half_life_hours: float,
) -> SignalInput:
    dimension = DIMENSION_MAP.get(
        signal.signal_type.strip().lower()
    )

    if dimension is None:
        raise ValueError(
            f"Unsupported signal type: {signal.signal_type}"
        )

    return SignalInput(
        dimension=dimension,
        normalized_value=normalized_value,
        age_hours=age_hours,
        half_life_hours=half_life_hours,
        source=signal.source,
    )
