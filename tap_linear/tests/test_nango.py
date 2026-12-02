from datetime import datetime, timedelta, timezone
from unittest import mock

import pytest

from tap_linear import nango
from tap_linear.tap import TapLinear

NANGO_CONFIG = {
    "nango_secret_key": "secret",
    "nango_connection_id": "conn-1",
}


class FakeResponse:
    def __init__(self, payload, status_code=200):
        self.payload = payload
        self.status_code = status_code
        self.ok = status_code < 400
        self.reason = ""

    def json(self):
        return self.payload


def connection(token="token-1", minutes=60):
    expires_at = None
    if minutes is not None:
        expires_at = (datetime.now(timezone.utc) + timedelta(minutes=minutes)).strftime(
            "%Y-%m-%dT%H:%M:%S.000Z"
        )
    return FakeResponse(
        {"credentials": {"access_token": token, "expires_at": expires_at}}
    )


@pytest.fixture(autouse=True)
def empty_cache():
    nango._token_cache.update(token=None, refresh_at=None)
    yield
    nango._token_cache.update(token=None, refresh_at=None)


@mock.patch("tap_linear.nango.requests.get")
def test_token_is_cached_until_close_to_expiry(mock_get):
    mock_get.return_value = connection()

    assert nango.nango_access_token(NANGO_CONFIG) == "token-1"
    assert nango.nango_access_token(NANGO_CONFIG) == "token-1"

    assert mock_get.call_count == 1
    assert mock_get.call_args.kwargs["params"] == {"provider_config_key": "linear"}


@mock.patch("tap_linear.nango.requests.get")
def test_token_is_fetched_again_once_close_to_expiry(mock_get):
    mock_get.side_effect = [connection("first"), connection("second")]
    nango.nango_access_token(NANGO_CONFIG)
    nango._token_cache["refresh_at"] = datetime.now(timezone.utc) - timedelta(seconds=1)

    assert nango.nango_access_token(NANGO_CONFIG) == "second"


@mock.patch("tap_linear.nango.requests.get")
def test_token_about_to_expire_is_force_refreshed(mock_get):
    mock_get.side_effect = [connection("stale", minutes=5), connection("fresh")]

    assert nango.nango_access_token(NANGO_CONFIG) == "fresh"
    assert mock_get.call_args.kwargs["params"]["force_refresh"] == "true"


@mock.patch("tap_linear.nango.requests.get")
def test_non_expiring_token_is_kept(mock_get):
    mock_get.return_value = connection(minutes=None)

    nango.nango_access_token(NANGO_CONFIG)
    nango.nango_access_token(NANGO_CONFIG)

    assert mock_get.call_count == 1


@mock.patch("tap_linear.nango.requests.get")
def test_client_error_is_raised_without_retry(mock_get):
    mock_get.return_value = FakeResponse(
        {"error": {"code": "unknown_connection", "message": "gone"}}, 404
    )

    with pytest.raises(nango.NangoError, match="unknown_connection: gone"):
        nango.nango_access_token(NANGO_CONFIG)
    assert mock_get.call_count == 1


@mock.patch("tap_linear.nango.requests.get")
def test_streams_send_the_nango_token_as_bearer(mock_get):
    mock_get.return_value = connection()
    tap = TapLinear(
        config={**NANGO_CONFIG, "nango_provider_config_key": "linear-bilanc"}
    )
    stream = tap.discover_streams()[0]

    headers = stream.authenticator.auth_headers

    assert headers["Authorization"] == "Bearer token-1"
    assert mock_get.call_args.kwargs["params"]["provider_config_key"] == "linear-bilanc"
