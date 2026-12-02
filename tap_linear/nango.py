from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional

import backoff
import requests

NANGO_API_URL = "https://api.nango.dev"
NANGO_REQUEST_TIMEOUT = 30
NANGO_EXPIRY_MARGIN = timedelta(minutes=20)
DEFAULT_PROVIDER_CONFIG_KEY = "linear"

_token_cache: Dict[str, Any] = {"token": None, "refresh_at": None}


class NangoServerError(Exception):
    pass


class NangoError(Exception):
    pass


def uses_nango(config: Dict[str, Any]) -> bool:
    return bool(config.get("nango_secret_key") and config.get("nango_connection_id"))


def nango_error_details(response: requests.Response) -> str:
    try:
        error = response.json().get("error")
    except (ValueError, AttributeError):
        error = None
    if isinstance(error, dict):
        details = ": ".join(
            str(part) for part in (error.get("code"), error.get("message")) if part
        )
        if details:
            return details
    if isinstance(error, str) and error:
        return error
    return (response.reason or "").strip() or f"HTTP {response.status_code}"


@backoff.on_exception(
    backoff.expo,
    (requests.Timeout, requests.ConnectionError, NangoServerError),
    max_tries=5,
    factor=2,
)
def fetch_nango_connection(
    config: Dict[str, Any], force_refresh: bool = False
) -> Dict[str, Any]:
    provider_config_key = (
        config.get("nango_provider_config_key") or DEFAULT_PROVIDER_CONFIG_KEY
    )
    params = {"provider_config_key": provider_config_key}
    if force_refresh:
        params["force_refresh"] = "true"
    response = requests.get(
        f"{NANGO_API_URL}/connection/{config['nango_connection_id']}",
        headers={"Authorization": f"Bearer {config['nango_secret_key']}"},
        params=params,
        timeout=NANGO_REQUEST_TIMEOUT,
    )
    if response.status_code >= 500:
        raise NangoServerError(
            f"Nango returned {response.status_code}: {nango_error_details(response)}"
        )
    if not response.ok:
        raise NangoError(
            f"Nango returned {response.status_code} for connection "
            f"{config['nango_connection_id']} ({provider_config_key}): "
            f"{nango_error_details(response)}"
        )
    return response.json()


def parse_expires_at(expires_at: Optional[str]) -> Optional[datetime]:
    if not expires_at:
        return None
    parsed = datetime.fromisoformat(expires_at.replace("Z", "+00:00"))
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


def nango_access_token(config: Dict[str, Any]) -> str:
    now = datetime.now(timezone.utc)
    refresh_at = _token_cache["refresh_at"]
    if _token_cache["token"] and (refresh_at is None or now < refresh_at):
        return _token_cache["token"]

    credentials = fetch_nango_connection(config).get("credentials") or {}
    expiry = parse_expires_at(credentials.get("expires_at"))
    if expiry and expiry - NANGO_EXPIRY_MARGIN <= now:
        credentials = (
            fetch_nango_connection(config, force_refresh=True).get("credentials") or {}
        )
        expiry = parse_expires_at(credentials.get("expires_at"))

    token = credentials.get("access_token") or credentials.get("apiKey")
    if not token:
        raise NangoError("Nango connection has no access token")
    _token_cache["token"] = token
    _token_cache["refresh_at"] = expiry - NANGO_EXPIRY_MARGIN if expiry else None
    return token
