"""OMDb and TMDb take the API key in the URL, so errors must not quote it."""

from collections.abc import Callable

import httpx
import pytest

from movie_planner.omdb import OmdbClient
from movie_planner.tmdb import TmdbClient


def _refusing(base_url: str) -> httpx.Client:
    transport = httpx.MockTransport(lambda _: httpx.Response(401, json={}))
    return httpx.Client(transport=transport, base_url=base_url)


def _ask_omdb() -> None:
    OmdbClient("SECRETKEY", http_client=_refusing("https://omdb.example")).lookup(title="x")


def _ask_tmdb() -> None:
    client = TmdbClient("SECRETKEY", http_client=_refusing("https://tmdb.example"))
    client.lookup_movie_details(imdb_id="tt0000001")


@pytest.mark.parametrize(
    ("ask", "host"), [(_ask_omdb, "omdb.example"), (_ask_tmdb, "tmdb.example")]
)
def test_an_http_error_names_the_status_and_host_but_not_the_key(
    ask: Callable[[], None], host: str
) -> None:
    with pytest.raises(httpx.HTTPStatusError) as exc_info:
        ask()

    message = str(exc_info.value)
    assert message.startswith("401 Unauthorized from https://" + host + "/")
    assert "SECRETKEY" not in message
    assert "?" not in message
    # A traceback must not print the original, keyed message underneath.
    assert exc_info.value.__suppress_context__
    # Callers still get the exchange to act on.
    assert exc_info.value.response.status_code == 401
    assert exc_info.value.request.url.host == host
