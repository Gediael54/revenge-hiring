"""The Supabase project's public signing keys (JWKS), fetched over HTTP and cached in memory."""

import json
import threading
import time
import urllib.request
from collections.abc import Callable
from typing import Any

from jwt import PyJWK, PyJWKSet, PyJWTError

# Short: the fetch runs inside a request, and Supabase answers from its edge cache.
FETCH_TIMEOUT_SECONDS = 3.0
# A JWKS is a few hundred bytes; anything this large is not one.
MAX_RESPONSE_BYTES = 64 * 1024
# An unknown kid refetches the set (a rotated key), but at most this often: tokens with made-up kids
# must not turn into one request to Supabase each.
MIN_REFRESH_INTERVAL_SECONDS = 10.0

Fetch = Callable[[], dict[str, Any]]
Clock = Callable[[], float]


class JwksUnavailableError(Exception):
    """The key set could not be fetched or read; no key can be trusted."""


class UnknownKeyError(Exception):
    """No key in the (freshly fetched) set has the token's kid."""


def http_fetch(url: str) -> Fetch:
    """A fetch that GETs ``url`` and parses the JSON body; any failure becomes JwksUnavailableError."""

    def fetch() -> dict[str, Any]:
        request = urllib.request.Request(url, headers={"Accept": "application/json"})  # noqa: S310  # http(s) only: Settings.supabase_url is an HttpUrl
        try:
            with urllib.request.urlopen(request, timeout=FETCH_TIMEOUT_SECONDS) as response:  # noqa: S310  # same
                body = response.read(MAX_RESPONSE_BYTES + 1)
        except OSError as error:  # URLError, HTTPError and timeouts are all OSError
            raise JwksUnavailableError(f"fetching {url} failed: {error}") from error
        if len(body) > MAX_RESPONSE_BYTES:
            raise JwksUnavailableError(f"{url} answered more than {MAX_RESPONSE_BYTES} bytes")
        try:
            data = json.loads(body)
        except ValueError as error:
            raise JwksUnavailableError(f"{url} did not answer JSON") from error
        if not isinstance(data, dict):
            raise JwksUnavailableError(f"{url} did not answer a JSON object")
        return data

    return fetch


class JwksCache:
    """Keys by kid. The set is fetched on first use, again after ``ttl_seconds``, and again (rate limited)
    when a token names a kid the set does not have, so a rotated key is picked up without waiting for the TTL.
    A failed fetch is not cached: the next request tries again."""

    def __init__(
        self,
        fetch: Fetch,
        ttl_seconds: float,
        min_refresh_interval_seconds: float = MIN_REFRESH_INTERVAL_SECONDS,
        clock: Clock = time.monotonic,
    ) -> None:
        self._fetch = fetch
        self._ttl = ttl_seconds
        self._min_refresh_interval = min_refresh_interval_seconds
        self._clock = clock
        self._lock = threading.Lock()
        self._keys: dict[str, PyJWK] | None = None
        self._fetched_at = 0.0

    def get(self, kid: str) -> PyJWK:
        """The key with this kid. Raises UnknownKeyError, or JwksUnavailableError if the set cannot be had."""
        with self._lock:
            now = self._clock()
            keys = self._keys
            if keys is None or now - self._fetched_at >= self._ttl:
                keys = self._refresh(now)
            key = keys.get(kid)
            if key is None and now - self._fetched_at >= self._min_refresh_interval:
                key = self._refresh(now).get(kid)
            if key is None:
                raise UnknownKeyError(kid)
            return key

    def _refresh(self, now: float) -> dict[str, PyJWK]:
        data = self._fetch()
        try:
            key_set = PyJWKSet.from_dict(data)
        except PyJWTError as error:
            raise JwksUnavailableError(f"unusable JWKS: {error}") from error
        self._keys = {key.key_id: key for key in key_set if key.key_id}
        self._fetched_at = now
        return self._keys
