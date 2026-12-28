"""Database access as the signed-in user: Supabase's REST API (PostgREST) called with the project's public key
and the user's own access token, so Row Level Security decides what each call may read and write, exactly as
for the site. Nothing here holds a privileged key.

Only the calls the modules need: ``select`` (a query in PostgREST's syntax), ``update``, ``insert``,
``delete`` and ``run`` (a function)."""

from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable, Mapping
from concurrent.futures import ThreadPoolExecutor
from typing import Annotated, Any

from fastapi import Depends, HTTPException, status

from app.shared.auth import CurrentUser
from app.shared.settings import Settings, get_settings

TIMEOUT_SECONDS = 10
PARALLEL_READS = 8  # tables read at once by select_many
HTTP_ERROR = 400

# (method, url, headers, body) -> (status, body)
Transport = Callable[[str, str, Mapping[str, str], bytes | None], tuple[int, bytes]]


class DatabaseError(RuntimeError):
    """The database answered an error, or could not be reached. ``code`` is Postgres' error code when the
    database gave one (``23514``: a check constraint refused the value)."""

    def __init__(self, message: str, code: str | None = None) -> None:
        super().__init__(message)
        self.code = code


CHECK_VIOLATION = "23514"
UNIQUE_VIOLATION = "23505"


def _error_code(answer: bytes) -> str | None:
    try:
        body = json.loads(answer)
    except ValueError:
        return None
    code = body.get("code") if isinstance(body, dict) else None
    return code if isinstance(code, str) else None


def urllib_transport(
    method: str, url: str, headers: Mapping[str, str], body: bytes | None
) -> tuple[int, bytes]:
    request = urllib.request.Request(url, data=body, method=method, headers=dict(headers))  # noqa: S310  # http(s) only: Settings.supabase_url is an HttpUrl
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:  # noqa: S310  # same
            return response.status, response.read()
    except urllib.error.HTTPError as error:
        return error.code, error.read()
    except OSError as error:  # URLError and timeouts
        raise DatabaseError(f"{method} {url} failed: {error}") from error


class Database:
    """PostgREST as one user."""

    def __init__(
        self, base_url: str, public_key: str, token: str, transport: Transport = urllib_transport
    ) -> None:
        self._rest = base_url.rstrip("/") + "/rest/v1/"
        self._headers = {
            "apikey": public_key,
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
        self._transport = transport

    def _call(
        self, method: str, table: str, query: Mapping[str, str], body: object = None, prefer: str = ""
    ) -> Any:  # noqa: ANN401 - PostgREST answers JSON
        url = self._rest + table + ("?" + urllib.parse.urlencode(query) if query else "")
        headers = {**self._headers, **({"Prefer": prefer} if prefer else {})}
        data = None if body is None else json.dumps(body, ensure_ascii=False).encode()
        code, answer = self._transport(method, url, headers, data)
        if code >= HTTP_ERROR:
            raise DatabaseError(
                f"{method} {table}: {code} {answer[:300].decode(errors='replace')}", _error_code(answer)
            )
        return json.loads(answer) if answer else None

    def select(self, table: str, query: Mapping[str, str]) -> list[dict[str, Any]]:
        """Rows of ``table``; ``query`` in PostgREST's syntax ({"select": "id,nome", "id": "eq.3"})."""
        rows: list[dict[str, Any]] = self._call("GET", table, query)
        return rows

    def select_many(self, queries: Mapping[str, Mapping[str, str]]) -> dict[str, list[dict[str, Any]]]:
        """Several reads at once ({name: query}; the name is the table, or "table#label" for a second read of
        the same table): one request each, in parallel, since each waits on the network."""
        with ThreadPoolExecutor(max_workers=PARALLEL_READS) as pool:
            rows = pool.map(lambda name: self.select(name.split("#")[0], queries[name]), list(queries))
            return dict(zip(queries, rows, strict=True))

    def update(
        self, table: str, values: Mapping[str, Any], filters: Mapping[str, str]
    ) -> list[dict[str, Any]]:
        """Updates the rows ``filters`` match (and RLS lets this user change); returns them."""
        rows: list[dict[str, Any]] = self._call("PATCH", table, filters, values, "return=representation")
        return rows

    def insert(self, table: str, row: Mapping[str, Any]) -> None:
        self._call("POST", table, {}, row, "return=minimal")

    def run(self, function: str, arguments: Mapping[str, Any]) -> None:
        """Calls a function of the database (one transaction), as this user."""
        self._call("POST", f"rpc/{function}", {}, arguments)

    def delete(self, table: str, filters: Mapping[str, str]) -> list[dict[str, Any]]:
        """Deletes the rows ``filters`` match (and RLS lets this user delete); returns them."""
        rows: list[dict[str, Any]] = self._call("DELETE", table, filters, prefer="return=representation")
        return rows


def get_database(user: CurrentUser, settings: Annotated[Settings, Depends(get_settings)]) -> Database:
    """FastAPI dependency: the database as the caller (tests override it)."""
    if settings.supabase_anon_key is None:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Database not configured")
    return Database(str(settings.supabase_url), settings.supabase_anon_key, user.access_token)


UserDatabase = Annotated[Database, Depends(get_database)]
