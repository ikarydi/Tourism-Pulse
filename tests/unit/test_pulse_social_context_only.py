"""Social-media signals (YouTube search counts and per-category video
mentions) are context only until Gate 4 is scored: stored and queryable,
but they must not move any Pulse dimension.
"""

from fastapi.testclient import TestClient
from tourism_pulse_api.main import app
from tourism_pulse_api.pulse.signal_adapter import CONTEXT_ONLY_SIGNAL_TYPES

client = TestClient(app)

OBSERVED_AT = "2026-12-04T10:00:00Z"


def _create_place(name: str) -> int:
    destination_response = client.post(
        "/destinations",
        json={"country_code": "EL", "name": f"{name} Destination"},
    )
    assert destination_response.status_code == 201
    destination_id = destination_response.json()["id"]

    place_response = client.post(
        f"/destinations/{destination_id}/places",
        json={"name": name, "place_type": "destination"},
    )
    assert place_response.status_code == 201
    return place_response.json()["id"]


def _post_signal(place_id: int, signal_type: str, value: float, unit: str, source: str) -> None:
    response = client.post(
        f"/places/{place_id}/signals",
        json={
            "signal_type": signal_type,
            "value": value,
            "unit": unit,
            "observed_at": OBSERVED_AT,
            "source": source,
        },
    )
    assert response.status_code == 201


def test_youtube_signal_types_are_context_only() -> None:
    assert CONTEXT_ONLY_SIGNAL_TYPES == {
        "search_interest",
        "video_event_mentions",
        "video_risk_mentions",
        "video_economic_mentions",
    }


def test_social_signals_alone_produce_no_pulse() -> None:
    place_id = _create_place("Social Only Place")
    _post_signal(place_id, "search_interest", 1_000_000, "results", "youtube")
    _post_signal(place_id, "video_risk_mentions", 40, "results", "youtube")

    assert client.get(f"/places/{place_id}/pulse?persist=false").status_code == 422


def test_capped_search_interest_does_not_change_the_score() -> None:
    baseline_id = _create_place("Baseline Place")
    _post_signal(baseline_id, "weather_comfort", 55.0, "percent", "open-meteo")
    _post_signal(baseline_id, "wikipedia_pageviews", 3_000, "views", "wikipedia")

    with_social_id = _create_place("Social Place")
    _post_signal(with_social_id, "weather_comfort", 55.0, "percent", "open-meteo")
    _post_signal(with_social_id, "wikipedia_pageviews", 3_000, "views", "wikipedia")
    _post_signal(with_social_id, "search_interest", 1_000_000, "results", "youtube")
    _post_signal(with_social_id, "video_economic_mentions", 500, "results", "youtube")

    baseline = client.get(f"/places/{baseline_id}/pulse?persist=false").json()
    with_social = client.get(f"/places/{with_social_id}/pulse?persist=false").json()

    assert with_social["dimensions"] == baseline["dimensions"]
    assert with_social["pulse"] == baseline["pulse"]

    # Still stored and queryable as context.
    signals = client.get(f"/places/{with_social_id}/signals").json()
    assert any(s["signal_type"] == "search_interest" for s in signals)
