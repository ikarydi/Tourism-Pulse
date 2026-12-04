import json
import urllib.parse
from pathlib import Path

import pytest
from tourism_pulse_api.ingestion.bluesky.client import search_url
from tourism_pulse_api.ingestion.bluesky.parser import parse_search_page
from tourism_pulse_api.ingestion.bluesky.service import month_result

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "bluesky_search_budapest_sample.json"


def test_contract_reads_text_language_and_cursor() -> None:
    page = parse_search_page(FIXTURE.read_text(encoding="utf-8"))
    assert page.cursor == "100"
    assert page.texts[0] == "Budapest Christmas market is so crowded tonight"
    assert page.languages == ["en", "hu", "unknown"]


@pytest.mark.parametrize("text", ["nope", "{}", '{"posts": [{"uri": "x"}]}'])
def test_contract_rejects_unexpected_shapes(text: str) -> None:
    with pytest.raises(ValueError):
        parse_search_page(text)


def test_search_is_bounded_to_the_month() -> None:
    url = search_url(
        query="Budapest", since="2026-10-01T00:00:00Z", until="2026-11-01T00:00:00Z", cursor=None
    )
    params = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(url).query))
    assert params == {
        "q": "Budapest",
        "sort": "latest",
        "since": "2026-10-01T00:00:00Z",
        "until": "2026-11-01T00:00:00Z",
        "limit": "100",
    }


def _page(texts: list[str], cursor: str | None) -> str:
    return json.dumps(
        {"cursor": cursor, "posts": [{"record": {"text": t, "langs": ["en"]}} for t in texts]}
    )


def test_month_is_paged_to_the_end() -> None:
    pages = {None: _page(["crowded", "nice"], "2"), "2": _page(["queue again"], None)}
    result = month_result(lambda cursor: pages[cursor])
    assert result is not None
    assert result.posts == 3
    assert result.felt_pressure_share == pytest.approx(2 / 3)
    assert result.languages == {"en": 3}


def test_month_over_the_page_cap_is_not_stored() -> None:
    assert month_result(lambda cursor: _page(["x"], "more"), max_pages=3) is None


class _Response:
    def __init__(self, text: str) -> None:
        self._text = text

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def read(self) -> bytes:
        return self._text.encode()


def _http_error(code: int):
    import urllib.error
    from email.message import Message

    return urllib.error.HTTPError("https://bsky.social", code, "error", Message(), None)


def test_search_retries_a_bad_gateway(monkeypatch) -> None:
    from tourism_pulse_api.ingestion.bluesky import client

    answers = [_http_error(502), _http_error(503), _Response('{"posts": []}')]

    def fake_urlopen(*_args, **_kwargs):
        answer = answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer

    monkeypatch.setattr(client.urllib.request, "urlopen", fake_urlopen)
    monkeypatch.setattr(client.time, "sleep", lambda _seconds: None)

    text = client.search_page(token="t", query="Crete", since="a", until="b", cursor=None)

    assert text == '{"posts": []}'
    assert answers == []


def test_search_does_not_retry_a_client_error(monkeypatch) -> None:
    import urllib.error

    import pytest
    from tourism_pulse_api.ingestion.bluesky import client

    calls = []

    def fake_urlopen(*_args, **_kwargs):
        calls.append(1)
        raise _http_error(400)

    monkeypatch.setattr(client.urllib.request, "urlopen", fake_urlopen)
    monkeypatch.setattr(client.time, "sleep", lambda _seconds: None)

    with pytest.raises(urllib.error.HTTPError):
        client.search_page(token="t", query="Crete", since="a", until="b", cursor=None)
    assert len(calls) == 1
