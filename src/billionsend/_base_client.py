"""HTTP plumbing shared by the sync and async clients."""

from __future__ import annotations

import asyncio
import email.utils
import json
import os
import random
import time
import uuid
from collections.abc import Callable, Mapping
from typing import TYPE_CHECKING, Any
from urllib.parse import quote

import httpx

from ._exceptions import (
    APIConnectionError,
    APIError,
    APITimeoutError,
    AuthenticationError,
    BillionSendError,
    RateLimitError,
    error_class,
)
from ._version import __version__

if TYPE_CHECKING:
    from ._streaming import AsyncEventStream, EventStream

__all__ = ["READ_ERRORS", "AsyncAPIClient", "SyncAPIClient", "encode_path"]

DEFAULT_BASE_URL = "https://api.billionsend.com"
DEFAULT_TIMEOUT = 60.0
DEFAULT_MAX_RETRIES = 2
# An event stream sends a keepalive comment every 15 seconds; a read that waits
# far longer than that means the connection is gone.
STREAM_READ_TIMEOUT = 60.0
# A Retry-After longer than this is not waited out: the error is raised at once.
MAX_RETRY_DELAY = 60.0
# A retry of a keyed request can meet the first attempt still running on the server.
CONCURRENT_IDEMPOTENT = "concurrent_idempotent_requests"
IDEMPOTENT_METHODS = frozenset({"GET", "HEAD", "OPTIONS", "PUT", "DELETE"})

# What httpx raises while it gets or reads an answer: the connection (``TransportError``)
# and a body it cannot decode, such as broken gzip (``DecodingError``).
READ_ERRORS = (httpx.TransportError, httpx.DecodingError)

Timeout = float | httpx.Timeout
QueryValue = str | int | float | bool | None


def encode_path(value: str | int) -> str:
    """Encode one path segment (an id, or an inbox address such as support@example.com).

    An empty value is refused: ``/emails/`` is the list, so a missing id would
    quietly run another operation and hand back its answer. So are ``.`` and
    ``..``: a URL folds them away (``/emails/..`` is ``/``), and the request
    would go to another route.
    """
    text = str(value)
    if text == "":
        raise ValueError("A path parameter cannot be empty")
    if text in (".", ".."):
        raise ValueError(f"A path parameter cannot be {text!r}")
    return quote(text, safe="@")


def encode_query(query: Mapping[str, Any] | None) -> list[tuple[str, QueryValue]]:
    """Drop unset values and empty lists, write booleans as true/false and lists
    comma-separated in one key."""

    def text(item: Any) -> str:
        if isinstance(item, bool):
            return "true" if item else "false"
        return str(item)

    pairs: list[tuple[str, QueryValue]] = []
    for key, value in (query or {}).items():
        if value is None:
            continue
        if isinstance(value, (list, tuple)):
            if value:  # an empty list is "no filter": ``key=`` would be refused as a value
                pairs.append((key, ",".join(text(item) for item in value)))
        else:
            pairs.append((key, text(value)))
    return pairs


def _named(file: tuple[Any, ...]) -> tuple[Any, ...]:
    """A file tuple whose name cannot end its header line: a name is written between quotes
    as UTF-8 (``"`` as ``%22`` by httpx); a line break in it becomes ``%0D`` / ``%0A``,
    whatever httpx version writes it."""
    name = str(file[0]).replace("\r", "%0D").replace("\n", "%0A")
    return (name, *file[1:])


def _file(key: str, value: Any) -> tuple[Any, ...]:
    """A bare file: an open file keeps its own name (``logo.png``), anything else the field's."""
    name = getattr(value, "name", None)
    if isinstance(name, str) and name and not name.startswith("<"):
        return _named((os.path.basename(name), value))
    return (key, value)


def encode_form(
    form: Mapping[str, Any] | None,
) -> tuple[dict[str, str] | None, list[tuple[str, Any]] | None]:
    """Split a multipart form into its text fields and its files.

    A ``bytes`` value, a binary file object or a tuple of (file name, content
    [, content type]) is a file; a ``dict`` or ``list`` is a text field encoded
    as JSON; anything else is a text field as it is. httpx writes
    the multipart boundary and the ``Content-Type`` header.
    """
    if form is None:
        return None, None
    data: dict[str, str] = {}
    files: list[tuple[str, Any]] = []
    for key, value in form.items():
        if value is None:
            continue
        if isinstance(value, bytes | tuple) or hasattr(value, "read"):
            files.append((key, _named(value) if isinstance(value, tuple) else _file(key, value)))
        elif isinstance(value, dict | list):
            data[key] = json.dumps(value, separators=(",", ":"))
        elif isinstance(value, bool):
            data[key] = "true" if value else "false"
        else:
            data[key] = str(value)
    return data, files


def parse_retry_after(response: httpx.Response) -> float | None:
    header = response.headers.get("retry-after")
    if not header:
        return None
    try:
        return max(0.0, float(header))
    except ValueError:
        pass
    try:
        when = email.utils.parsedate_to_datetime(header)
    except (TypeError, ValueError):
        return None
    return max(0.0, when.timestamp() - time.time())


def error_from_response(response: httpx.Response) -> BillionSendError:
    """Map an error answer to the matching exception, keeping the API's error shape."""
    status = response.status_code
    name = "application_error"
    message = response.reason_phrase or f"HTTP {status}"
    try:
        body = response.json()
    except (json.JSONDecodeError, UnicodeDecodeError):
        text = response.text.strip()
        if text:
            message = text[:500]
    else:
        if isinstance(body, dict):
            if isinstance(body.get("name"), str):
                name = body["name"]
            if isinstance(body.get("message"), str):
                message = body["message"]
    cls = error_class(status)
    if cls is RateLimitError:
        return RateLimitError(
            message,
            name=name,
            status_code=status,
            response=response,
            retry_after=parse_retry_after(response),
        )
    if cls is APIError:
        return APIError(
            message,
            name=name,
            status_code=status,
            response=response,
            retry_after=parse_retry_after(response),
        )
    return cls(message, name=name, status_code=status, response=response)


def parse_json(response: httpx.Response) -> Any:
    """The answer's JSON; ``None`` for a success with no body (a 204, say), which is
    a call that worked, not a failure to read one."""
    if not response.content.strip():
        return None
    try:
        return response.json()
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        content_type = response.headers.get("content-type") or "no content type"
        raise BillionSendError(
            f"Expected a JSON answer, got {content_type}",
            name="application_error",
            status_code=response.status_code,
            response=response,
        ) from exc


def connection_error(exc: httpx.TransportError | httpx.DecodingError) -> APIConnectionError:
    if isinstance(exc, httpx.TimeoutException):
        return APITimeoutError(f"Request timed out: {exc}" if str(exc) else "Request timed out")
    if isinstance(exc, httpx.DecodingError):
        return APIConnectionError(f"Could not read the response: {exc}")
    return APIConnectionError(f"Connection error: {exc}" if str(exc) else "Connection error")


def _merge(headers: dict[str, str], more: Mapping[str, str]) -> None:
    """Set headers, replacing any already there under another spelling of the name."""
    for name, value in more.items():
        for existing in [k for k in headers if k.lower() == name.lower()]:
            del headers[existing]
        headers[name] = value


def _check_headers(headers: Mapping[str, str]) -> None:
    """Refuse, before anything is sent, a header the transport would refuse: a name or
    value with a non-ASCII or control character (a line break could end the header
    line). Only the header's name is in the message, never its value (it may be a key)."""
    for name, value in headers.items():
        for part in (name, value):
            if not isinstance(part, str) or any(
                ord(c) > 126 or (ord(c) < 32 and c != "\t") or ord(c) == 127 for c in part
            ):
                raise BillionSendError(
                    f"The {name!r} header must be ASCII text without control characters",
                    name="invalid_header",
                )


def _clean_key(key: str | None) -> str | None:
    """The key as it goes into the header: a key read from a file or ``.env`` ends in a
    newline, so surrounding whitespace is dropped and a key of only whitespace is no key.
    A control character inside it could end the header line, so it is refused."""
    if key is None:
        return None
    key = key.strip()
    if any(ord(c) < 32 or ord(c) == 127 for c in key):
        raise ValueError("The API key must not contain control characters")
    return key or None


class BaseClient:
    api_key: str | None
    base_url: str
    timeout: Timeout
    max_retries: int

    def __init__(
        self,
        *,
        api_key: str | None,
        base_url: str | None,
        timeout: Timeout,
        max_retries: int,
        default_headers: Mapping[str, str] | None,
    ) -> None:
        if max_retries < 0:
            raise ValueError("max_retries must be 0 or more")
        self.api_key = _clean_key(
            api_key if api_key is not None else os.environ.get("BILLIONSEND_API_KEY")
        )
        resolved = base_url or os.environ.get("BILLIONSEND_BASE_URL") or DEFAULT_BASE_URL
        self.base_url = resolved.rstrip("/")
        self.timeout = timeout
        self.max_retries = max_retries
        self._default_headers = dict(default_headers or {})

    def _url(self, path: str) -> str:
        return self.base_url + path

    def _headers(
        self,
        *,
        auth: bool,
        has_body: bool,
        content_type: str | None = None,
        accept: str = "application/json",
        idempotency_key: str | None = None,
        headers: Mapping[str, str | None] | None = None,
        extra_headers: Mapping[str, str] | None = None,
    ) -> dict[str, str]:
        out = {"Accept": accept, "User-Agent": f"billionsend-python/{__version__}"}
        if auth:
            if not self.api_key:
                raise AuthenticationError(
                    "No API key: pass api_key= or set BILLIONSEND_API_KEY",
                    name="missing_api_key",
                )
            out["Authorization"] = f"Bearer {self.api_key}"
        if content_type is not None:
            out["Content-Type"] = content_type
        elif has_body:
            out["Content-Type"] = "application/json"
        if idempotency_key is not None:
            out["Idempotency-Key"] = idempotency_key
        _merge(out, self._default_headers)
        _merge(out, {k: v for k, v in (headers or {}).items() if v is not None})
        _merge(out, extra_headers or {})
        _check_headers(out)
        return out

    def _request_headers(
        self,
        *,
        auth: bool,
        has_body: bool,
        content_type: str | None = None,
        idempotency_key: str | None,
        auto_idempotency_key: bool,
        extra_headers: Mapping[str, str] | None,
        headers: Mapping[str, str | None] | None,
    ) -> tuple[dict[str, str], bool]:
        """The headers of a request, and whether it carries an idempotency key.

        A sending operation without a key gets a fresh one, so that the retries
        of this one call share it and the API sends the email once.
        """
        out = self._headers(
            auth=auth,
            has_body=has_body,
            content_type=content_type,
            idempotency_key=idempotency_key,
            headers=headers,
            extra_headers=extra_headers,
        )
        keyed = any(k.lower() == "idempotency-key" for k in out)
        if auto_idempotency_key and not keyed:
            out["Idempotency-Key"] = str(uuid.uuid4())
            keyed = True
        return out, keyed

    def _retry_delay(
        self,
        attempt: int,
        error: BillionSendError,
        *,
        method: str,
        keyed: bool,
        upload: bool = False,
        repeatable: bool = False,
    ) -> float | None:
        """Seconds to wait before retrying after ``error``, or None to raise it.

        Retried: a 429 for any method (the API answers it before it writes anything,
        so repeating is always safe); and, for requests that are safe to repeat (GET,
        PUT, DELETE…, or any request with an idempotency key), a 5xx or no answer at
        all, and for a keyed request whose first attempt is still running a 409
        concurrent_idempotent_requests. A multipart upload (``upload``) is treated as
        not safe to repeat whatever its method: a file object cannot be replayed, and
        only a 429 or an idempotency key makes it retried. A ``repeatable`` request is
        retried like a ``PUT`` whatever its method: the API answers a repeat with the
        first result.
        """
        if attempt >= self.max_retries:
            return None
        status = error.status_code
        safe = repeatable or (not upload and method in IDEMPOTENT_METHODS)
        if status != 429 and not safe and not keyed:
            return None
        if status == 429 or isinstance(error, APIConnectionError):
            pass
        elif status == 409:
            if not (keyed and error.name == CONCURRENT_IDEMPOTENT):
                return None
        elif status is None or status < 500:
            return None
        if error.response is not None:
            hinted = parse_retry_after(error.response)
            if hinted is not None:
                return hinted if hinted <= MAX_RETRY_DELAY else None
        base = min(0.5 * 2.0**attempt, 8.0)
        return base * (1 - 0.25 * random.random())  # noqa: S311 - jitter, not security

    def _build(
        self,
        http: httpx.Client | httpx.AsyncClient,
        method: str,
        path: str,
        *,
        query: Mapping[str, Any] | None,
        body: Any,
        form: Mapping[str, Any] | None,
        raw: bytes | str | None,
        headers: dict[str, str],
        timeout: Timeout | None,
    ) -> httpx.Request:
        content: bytes | None
        if raw is not None:
            content = raw.encode() if isinstance(raw, str) else raw
        else:
            content = None if body is None else json.dumps(body, separators=(",", ":")).encode()
        data, files = encode_form(form)
        effective = self.timeout if timeout is None else timeout
        return http.build_request(
            method,
            self._url(path),
            params=encode_query(query),
            content=content,
            data=data,
            files=files,
            headers=headers,
            timeout=effective,
        )

    def _stream_timeout(self, timeout: Timeout | None) -> httpx.Timeout:
        """The timeout of a stream's connection: its reads wait for the server's
        keepalive, so a silent connection (a NAT or proxy that dropped it without
        a reset) times out and the stream reconnects, and never waits forever."""
        chosen = self.timeout if timeout is None else timeout
        if isinstance(chosen, httpx.Timeout):
            if chosen.read is None:
                return httpx.Timeout(
                    connect=chosen.connect,
                    read=STREAM_READ_TIMEOUT,
                    write=chosen.write,
                    pool=chosen.pool,
                )
            return chosen
        return httpx.Timeout(chosen, read=max(chosen, STREAM_READ_TIMEOUT))


class SyncAPIClient(BaseClient):
    """Owns the ``httpx.Client`` and runs requests with retries."""

    _sleep: Callable[[float], None] = staticmethod(time.sleep)

    def __init__(
        self,
        *,
        api_key: str | None,
        base_url: str | None,
        timeout: Timeout,
        max_retries: int,
        default_headers: Mapping[str, str] | None,
        http_client: httpx.Client | None,
    ) -> None:
        super().__init__(
            api_key=api_key,
            base_url=base_url,
            timeout=timeout,
            max_retries=max_retries,
            default_headers=default_headers,
        )
        self._owns_http = http_client is None
        self._http = http_client or httpx.Client(timeout=timeout, follow_redirects=False)

    def request(
        self,
        method: str,
        path: str,
        *,
        query: Mapping[str, Any] | None = None,
        headers: Mapping[str, str | None] | None = None,
        body: Any = None,
        form: Mapping[str, Any] | None = None,
        raw: bytes | str | None = None,
        content_type: str | None = None,
        repeatable: bool = False,
        idempotency_key: str | None = None,
        auto_idempotency_key: bool = False,
        auth: bool = True,
        extra_headers: Mapping[str, str] | None = None,
        timeout: Timeout | None = None,
    ) -> Any:
        all_headers, keyed = self._request_headers(
            auth=auth,
            has_body=body is not None or raw is not None,
            content_type=content_type,
            idempotency_key=idempotency_key,
            auto_idempotency_key=auto_idempotency_key,
            headers=headers,
            extra_headers=extra_headers,
        )
        attempt = 0
        while True:
            request = self._build(
                self._http,
                method,
                path,
                query=query,
                body=body,
                form=form,
                raw=raw,
                headers=all_headers,
                timeout=timeout,
            )
            error: BillionSendError
            cause: Exception | None = None
            try:
                response = self._http.send(request)
            except READ_ERRORS as exc:
                error, cause = connection_error(exc), exc
            else:
                if response.is_success:
                    return parse_json(response)
                error = error_from_response(response)
                response.close()
            delay = self._retry_delay(
                attempt,
                error,
                method=method,
                keyed=keyed,
                upload=form is not None,
                repeatable=repeatable,
            )
            if delay is None:
                raise error from cause
            self._sleep(delay)
            attempt += 1

    def stream_events(
        self,
        path: str,
        *,
        query: Mapping[str, Any] | None = None,
        last_event_id: str | None = None,
        max_reconnects: int = 5,
        extra_headers: Mapping[str, str] | None = None,
        timeout: Timeout | None = None,
    ) -> EventStream:
        from ._streaming import EventStream

        stream = EventStream(
            self,
            path,
            query=query,
            last_event_id=last_event_id,
            max_reconnects=max_reconnects,
            extra_headers=extra_headers,
            timeout=timeout,
        )
        stream.open()
        return stream

    def open_stream(
        self,
        path: str,
        *,
        query: Mapping[str, Any] | None,
        last_event_id: str | None,
        extra_headers: Mapping[str, str] | None,
        timeout: Timeout | None,
    ) -> httpx.Response:
        """Open an event stream; raise the mapped error when the answer is not a stream."""
        headers = self._headers(
            auth=True,
            has_body=False,
            accept="text/event-stream",
            headers={"Last-Event-ID": last_event_id},
            extra_headers=extra_headers,
        )
        request = self._http.build_request(
            "GET",
            self._url(path),
            params=encode_query(query),
            headers=headers,
            timeout=self._stream_timeout(timeout),
        )
        try:
            response = self._http.send(request, stream=True)
        except READ_ERRORS as exc:
            raise connection_error(exc) from exc
        if not response.is_success:
            try:
                response.read()
            except READ_ERRORS as exc:
                raise connection_error(exc) from exc
            finally:
                response.close()
            raise error_from_response(response)
        return response

    def close(self) -> None:
        """Close the HTTP connections (only those of a client the SDK created)."""
        if self._owns_http:
            self._http.close()


class AsyncAPIClient(BaseClient):
    """Owns the ``httpx.AsyncClient`` and runs requests with retries."""

    async def _sleep(self, seconds: float) -> None:
        await asyncio.sleep(seconds)

    def __init__(
        self,
        *,
        api_key: str | None,
        base_url: str | None,
        timeout: Timeout,
        max_retries: int,
        default_headers: Mapping[str, str] | None,
        http_client: httpx.AsyncClient | None,
    ) -> None:
        super().__init__(
            api_key=api_key,
            base_url=base_url,
            timeout=timeout,
            max_retries=max_retries,
            default_headers=default_headers,
        )
        self._owns_http = http_client is None
        self._http = http_client or httpx.AsyncClient(timeout=timeout, follow_redirects=False)

    async def request(
        self,
        method: str,
        path: str,
        *,
        query: Mapping[str, Any] | None = None,
        headers: Mapping[str, str | None] | None = None,
        body: Any = None,
        form: Mapping[str, Any] | None = None,
        raw: bytes | str | None = None,
        content_type: str | None = None,
        repeatable: bool = False,
        idempotency_key: str | None = None,
        auto_idempotency_key: bool = False,
        auth: bool = True,
        extra_headers: Mapping[str, str] | None = None,
        timeout: Timeout | None = None,
    ) -> Any:
        all_headers, keyed = self._request_headers(
            auth=auth,
            has_body=body is not None or raw is not None,
            content_type=content_type,
            idempotency_key=idempotency_key,
            auto_idempotency_key=auto_idempotency_key,
            headers=headers,
            extra_headers=extra_headers,
        )
        attempt = 0
        while True:
            request = self._build(
                self._http,
                method,
                path,
                query=query,
                body=body,
                form=form,
                raw=raw,
                headers=all_headers,
                timeout=timeout,
            )
            error: BillionSendError
            cause: Exception | None = None
            try:
                response = await self._http.send(request)
            except READ_ERRORS as exc:
                error, cause = connection_error(exc), exc
            else:
                if response.is_success:
                    return parse_json(response)
                error = error_from_response(response)
                await response.aclose()
            delay = self._retry_delay(
                attempt,
                error,
                method=method,
                keyed=keyed,
                upload=form is not None,
                repeatable=repeatable,
            )
            if delay is None:
                raise error from cause
            await self._sleep(delay)
            attempt += 1

    async def stream_events(
        self,
        path: str,
        *,
        query: Mapping[str, Any] | None = None,
        last_event_id: str | None = None,
        max_reconnects: int = 5,
        extra_headers: Mapping[str, str] | None = None,
        timeout: Timeout | None = None,
    ) -> AsyncEventStream:
        from ._streaming import AsyncEventStream

        stream = AsyncEventStream(
            self,
            path,
            query=query,
            last_event_id=last_event_id,
            max_reconnects=max_reconnects,
            extra_headers=extra_headers,
            timeout=timeout,
        )
        await stream.open()
        return stream

    async def open_stream(
        self,
        path: str,
        *,
        query: Mapping[str, Any] | None,
        last_event_id: str | None,
        extra_headers: Mapping[str, str] | None,
        timeout: Timeout | None,
    ) -> httpx.Response:
        headers = self._headers(
            auth=True,
            has_body=False,
            accept="text/event-stream",
            headers={"Last-Event-ID": last_event_id},
            extra_headers=extra_headers,
        )
        request = self._http.build_request(
            "GET",
            self._url(path),
            params=encode_query(query),
            headers=headers,
            timeout=self._stream_timeout(timeout),
        )
        try:
            response = await self._http.send(request, stream=True)
        except READ_ERRORS as exc:
            raise connection_error(exc) from exc
        if not response.is_success:
            try:
                await response.aread()
            except READ_ERRORS as exc:
                raise connection_error(exc) from exc
            finally:
                await response.aclose()
            raise error_from_response(response)
        return response

    async def close(self) -> None:
        """Close the HTTP connections (only those of a client the SDK created)."""
        if self._owns_http:
            await self._http.aclose()
