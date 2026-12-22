from __future__ import annotations

import asyncio
import json
import logging
import math
import re
import time
import uuid
from collections.abc import Awaitable, Callable
from contextlib import AsyncExitStack, asynccontextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from functools import wraps
from typing import Any

from app.core.config import Settings
from app.core.errors import AppError
from app.providers.food.base import CART_CAP_RUPEES, Cart, CartLine, MealCandidate, MealQuery, PlacedOrder
from app.services.swiggy_oauth import get_valid_access_token

logger = logging.getLogger(__name__)

MCP_TIMEOUT_SECONDS = 12.0
MAX_SEARCH_QUERIES = 2
MAX_QUOTE_CANDIDATES = 4
MAX_SCOPED_MENUS = 3
ETA_BUFFER_MINUTES = 10

_QUERY_BY_DIET = {
    "veg": ["veg thali", "veg biryani"],
    "nonveg": ["chicken biryani", "chicken roll"],
    "any": ["veg thali", "biryani"],
}

_RATE_LIMIT_CODES = {-32000}
_AUTH_CODES = {-32001}


@dataclass
class ToolOutput:
    """One tool result from a batch. `error` is set only for tolerant batches."""

    name: str
    data: Any = None
    error: str | None = None


@dataclass
class _HttpResult:
    status_code: int
    retry_after: int | None = None


@dataclass
class _McpSessionState:
    user_id: str
    token: str
    session: Any
    available: set[str]
    responses: list[_HttpResult]
    stack: AsyncExitStack


@dataclass
class _McpSessionScope:
    user_id: str
    session: _McpSessionState | None = None


_current_scope: ContextVar[_McpSessionScope | None] = ContextVar("swiggy_mcp_scope", default=None)


def _uses_mcp_session[Method: Callable[..., Awaitable[Any]]](method: Method) -> Method:
    """Reuse one MCP session across every tool call made by a high-level provider method."""

    @wraps(method)
    async def wrapper(self: Any, user: Any, *args: Any, **kwargs: Any) -> Any:
        async with self._session_scope(user.id):
            return await method(self, user, *args, **kwargs)

    return wrapper  # type: ignore[return-value]


def _retry_after_seconds(value: str | None) -> int | None:
    if not value:
        return None
    raw = value.strip()
    if raw.isdigit():
        return max(0, int(raw))
    try:
        when = parsedate_to_datetime(raw)
    except (TypeError, ValueError, OverflowError):
        return None
    if when.tzinfo is None:
        when = when.replace(tzinfo=UTC)
    return max(0, math.ceil((when - datetime.now(UTC)).total_seconds()))


class SwiggyFoodProvider:
    """Swiggy Food MCP adapter (Streamable HTTP, OAuth 2.1 bearer tokens).

    Every call below uses a documented Swiggy Food MCP tool and only documented arguments.
    Search results are joined to restaurant availability/ETA data, and every recommendation is
    priced by building a real one-item cart and reading `pricing.to_pay`. No price is invented.
    """

    name = "swiggy"

    def __init__(self, settings: Settings, session_factory: Any):
        self.settings = settings
        self.session_factory = session_factory

    # ------------------------------------------------------------------ MCP plumbing
    def _sdk(self) -> tuple[Any, Any, Any]:
        try:
            from mcp import ClientSession
            from mcp.client.streamable_http import create_mcp_http_client, streamable_http_client
        except Exception as exc:  # pragma: no cover - only when mcp is not installed
            raise AppError("MCP_UPSTREAM", "Swiggy MCP support is not installed.", 500) from exc
        return ClientSession, create_mcp_http_client, streamable_http_client

    @staticmethod
    def _headers(token: str) -> dict[str, str]:
        return {"Authorization": f"Bearer {token}", "Accept": "application/json, text/event-stream"}

    @staticmethod
    def _watch_responses(http_client: Any, responses: list[_HttpResult]) -> None:
        hooks = getattr(http_client, "event_hooks", None)
        if not isinstance(hooks, dict):
            return

        async def _record(response: Any) -> None:
            headers = getattr(response, "headers", None)
            retry_after = headers.get("retry-after") if hasattr(headers, "get") else None
            responses.append(
                _HttpResult(
                    status_code=int(getattr(response, "status_code", 0) or 0),
                    retry_after=_retry_after_seconds(retry_after),
                )
            )

        hooks.setdefault("response", []).append(_record)

    async def _log_call(
        self, *, user_id: str | None, tool: str, status: str, latency_ms: int, error_code: str | None, request_id: str
    ) -> None:
        from app.models.ops import McpCall

        try:
            async with self.session_factory() as db:
                db.add(
                    McpCall(
                        user_id=user_id,
                        tool=tool,
                        status=status,
                        latency_ms=latency_ms,
                        error_code=error_code,
                        request_id=request_id,
                    )
                )
                await db.commit()
        except Exception:  # logging must never break the order path
            logger.exception("Failed to persist MCP call log")

    @staticmethod
    def _parse_result(result: Any) -> Any:
        structured = getattr(result, "structured_content", None)
        if structured is None:
            structured = getattr(result, "structuredContent", None)
        if isinstance(structured, dict):
            # Some servers wrap the payload in {"result": ...}
            if set(structured.keys()) == {"result"}:
                return structured["result"]
            return structured
        texts: list[str] = []
        for block in getattr(result, "content", None) or []:
            text = getattr(block, "text", None)
            if text:
                texts.append(str(text))
        joined = "\n".join(texts).strip()
        if joined:
            try:
                return json.loads(joined)
            except json.JSONDecodeError:
                return {"text": joined}
        return {}

    @staticmethod
    def _error_message(payload: Any) -> str:
        if isinstance(payload, dict):
            error = payload.get("error")
            if isinstance(error, dict) and error.get("message"):
                return str(error["message"])
            if isinstance(error, str) and error.strip():
                return error.strip()
            if payload.get("message"):
                return str(payload["message"])
            if payload.get("statusMessage"):
                return str(payload["statusMessage"])
            if payload.get("text"):
                return str(payload["text"])[:300]
        return "Swiggy returned an error."

    @classmethod
    def _unwrap(cls, payload: Any) -> Any:
        """Return the tool payload from Swiggy's {success, data, message} envelope."""
        if not isinstance(payload, dict):
            return payload
        if payload.get("success") is False or payload.get("successful") is False:
            raise RuntimeError(cls._error_message(payload))
        if "success" in payload and "data" in payload:
            return payload.get("data") if payload.get("data") is not None else {}
        if set(payload.keys()) == {"result"}:
            return payload["result"]
        return payload

    @staticmethod
    def _looks_like_auth_error(text: str) -> bool:
        lowered = text.lower()
        return any(
            token in lowered
            for token in (
                "401",
                "unauthorized",
                "authentication required",
                "-32001",
                "token expired",
                "invalid token",
            )
        )

    @staticmethod
    def _is_rate_limit_text(text: str) -> bool:
        lowered = text.lower()
        return any(
            token in lowered
            for token in (
                "too many requests",
                "rate limit",
                "rate-limit",
                "ratelimit",
                "429",
                "-32000",
            )
        )

    @staticmethod
    def _exception_chain(exc: BaseException) -> list[BaseException]:
        found: list[BaseException] = []
        stack: list[BaseException] = [exc]
        seen: set[int] = set()
        while stack:
            item = stack.pop()
            if id(item) in seen:
                continue
            seen.add(id(item))
            found.append(item)
            subs = getattr(item, "exceptions", None)
            if subs:
                stack.extend(sub for sub in subs if isinstance(sub, BaseException))
        return found

    @staticmethod
    def _status_seen(responses: list[_HttpResult], start: int, status_code: int) -> bool:
        return any(item.status_code == status_code for item in responses[start:])

    @staticmethod
    def _rate_limit_response(
        responses: list[_HttpResult], start: int
    ) -> _HttpResult | None:
        for item in reversed(responses[start:]):
            if item.status_code == 429:
                return item
        return None

    def _classify_failure(
        self, responses: list[_HttpResult], start: int, exc: BaseException
    ) -> str:
        if self._rate_limit_response(responses, start) is not None:
            return "rate_limited"
        if self._status_seen(responses, start, 401):
            return "auth"
        for item in self._exception_chain(exc):
            code = getattr(item, "code", None)
            if code in _RATE_LIMIT_CODES:
                return "rate_limited"
            if code in _AUTH_CODES:
                return "auth"
            text = str(item)
            if self._is_rate_limit_text(text):
                return "rate_limited"
            if self._looks_like_auth_error(text):
                return "auth"
        return "other"

    def _rate_limit_error(self, responses: list[_HttpResult], start: int) -> AppError:
        result = self._rate_limit_response(responses, start)
        wait = result.retry_after if result is not None else None
        if wait is not None and wait > 0:
            unit = "second" if wait == 1 else "seconds"
            message = f"Swiggy is getting too many requests right now. Try again in {wait} {unit}."
        else:
            message = "Swiggy is getting too many requests right now. Wait a minute and try again."
        return AppError(
            "RATE_LIMITED",
            message,
            429,
            retryable=True,
            retry_after=wait if wait is not None and wait > 0 else None,
        )

    @staticmethod
    def _auth_error() -> AppError:
        return AppError("SWIGGY_AUTH_EXPIRED", "Swiggy sign-in expired. Reconnect Swiggy.", 401)

    @staticmethod
    async def _list_available_tools(session: Any) -> set[str]:
        from mcp import types

        available: set[str] = set()
        cursor: str | None = None
        while True:
            params = types.PaginatedRequestParams(cursor=cursor) if cursor else None
            response = await session.list_tools(params=params)
            available.update(tool.name for tool in response.tools)
            cursor = response.next_cursor
            if not cursor:
                break
        return available

    async def _open_session(self, user_id: str, token: str) -> _McpSessionState:
        ClientSession, create_http, streamable = self._sdk()
        responses: list[_HttpResult] = []
        stack = AsyncExitStack()

        async def _cleanup() -> None:
            try:
                await stack.aclose()
            except Exception:
                logger.debug("Failed to close Swiggy MCP transport cleanly", exc_info=True)

        try:
            http_client = create_http(headers=self._headers(token), timeout=None)
            self._watch_responses(http_client, responses)
            await stack.enter_async_context(http_client)
            streams = await stack.enter_async_context(
                streamable(self.settings.swiggy_mcp_url, http_client=http_client)
            )
            read_stream, write_stream = streams
            session = await stack.enter_async_context(ClientSession(read_stream, write_stream))
            state = _McpSessionState(
                user_id=user_id,
                token=token,
                session=session,
                available=set(),
                responses=responses,
                stack=stack,
            )
            async with asyncio.timeout(MCP_TIMEOUT_SECONDS * 2):
                await session.initialize()
                state.available = await self._list_available_tools(session)
            return state
        except BaseException as exc:
            await _cleanup()
            kind = self._classify_failure(responses, 0, exc)
            if kind == "rate_limited":
                raise self._rate_limit_error(responses, 0) from exc
            if kind == "auth":
                raise self._auth_error() from exc
            if isinstance(exc, AppError):
                raise
            if isinstance(exc, TimeoutError):
                raise AppError(
                    "MCP_TIMEOUT", "Swiggy is taking too long — try again.", 504, retryable=True
                ) from exc
            if isinstance(exc, asyncio.CancelledError) or not isinstance(exc, Exception):
                raise
            raise AppError(
                "MCP_UPSTREAM", "Swiggy MCP returned an error. Try again.", 502, retryable=True
            ) from exc

    @staticmethod
    async def _close_transport(state: _McpSessionState) -> None:
        try:
            await state.stack.aclose()
        except Exception:
            logger.debug("Failed to close Swiggy MCP session cleanly", exc_info=True)

    async def _close_active_session(self) -> None:
        scope = _current_scope.get()
        if scope is None or scope.session is None:
            return
        state = scope.session
        scope.session = None
        await self._close_transport(state)

    @asynccontextmanager
    async def _session_scope(self, user_id: str):
        existing = _current_scope.get()
        if existing is not None and existing.user_id == user_id:
            yield
            return
        scope = _McpSessionScope(user_id=user_id)
        token = _current_scope.set(scope)
        try:
            yield
        finally:
            _current_scope.reset(token)
            state = scope.session
            scope.session = None
            if state is not None:
                await self._close_transport(state)

    async def _ensure_session(
        self, user_id: str, *, token: str | None = None, replace: bool = False
    ) -> _McpSessionState:
        scope = _current_scope.get()
        if scope is None or scope.user_id != user_id:
            raise RuntimeError("Swiggy MCP call must run inside a session scope.")
        if replace:
            await self._close_active_session()
        elif scope.session is not None:
            return scope.session
        access_token = token or await get_valid_access_token(
            self.session_factory, self.settings, user_id
        )
        state = await self._open_session(user_id, access_token)
        scope.session = state
        return state

    async def _run_tools(
        self,
        state: _McpSessionState,
        calls: list[tuple[str, dict[str, Any]]],
        *,
        tolerant: bool,
    ) -> list[ToolOutput]:
        outputs: list[ToolOutput] = []
        for name, args in calls:
            if name not in state.available:
                message = f"Swiggy does not provide the required `{name}` capability."
                if tolerant:
                    outputs.append(ToolOutput(name, error=message))
                    continue
                raise AppError("MCP_CAPABILITY_UNAVAILABLE", message, 502)
            before = len(state.responses)
            try:
                async with asyncio.timeout(MCP_TIMEOUT_SECONDS * 2):
                    result = await state.session.call_tool(name, args)
            except TimeoutError as exc:
                raise AppError(
                    "MCP_TIMEOUT", "Swiggy is taking too long — try again.", 504, retryable=True
                ) from exc
            except Exception as exc:
                kind = self._classify_failure(state.responses, before, exc)
                if kind == "rate_limited":
                    raise self._rate_limit_error(state.responses, before) from exc
                if kind == "auth":
                    raise self._auth_error() from exc
                message = str(exc) or "Swiggy call failed."
                if tolerant:
                    outputs.append(ToolOutput(name, error=message))
                    continue
                raise AppError(
                    "MCP_UPSTREAM", "Swiggy MCP returned an error. Try again.", 502, retryable=True
                ) from exc
            if self._rate_limit_response(state.responses, before) is not None:
                raise self._rate_limit_error(state.responses, before)
            if self._status_seen(state.responses, before, 401):
                raise self._auth_error()
            is_error = bool(getattr(result, "is_error", False) or getattr(result, "isError", False))
            payload = self._parse_result(result)
            if is_error:
                message = self._error_message(payload)
                if self._is_rate_limit_text(message):
                    raise self._rate_limit_error(state.responses, before)
                if self._looks_like_auth_error(message):
                    raise self._auth_error()
                if tolerant:
                    outputs.append(ToolOutput(name, error=message))
                    continue
                raise AppError(
                    "MCP_UPSTREAM",
                    message[:300] or "Swiggy returned an error.",
                    502,
                    retryable=True,
                )
            try:
                data = self._unwrap(payload)
            except RuntimeError as exc:
                message = str(exc)
                if self._is_rate_limit_text(message):
                    raise self._rate_limit_error(state.responses, before) from exc
                if self._looks_like_auth_error(message):
                    raise self._auth_error() from exc
                if tolerant:
                    outputs.append(ToolOutput(name, error=message))
                    continue
                raise AppError(
                    "MCP_UPSTREAM",
                    "Swiggy MCP returned an error. Try again.",
                    502,
                    retryable=True,
                ) from exc
            outputs.append(ToolOutput(name, data=data))
        return outputs

    async def _run_batch(
        self, token: str, calls: list[tuple[str, dict[str, Any]]], *, tolerant: bool
    ) -> list[ToolOutput]:
        """Run one batch in its own session (kept for focused transport tests)."""
        state = await self._open_session("", token)
        try:
            return await self._run_tools(state, calls, tolerant=tolerant)
        finally:
            try:
                await state.stack.aclose()
            except Exception:
                logger.debug("Failed to close Swiggy MCP session cleanly", exc_info=True)

    async def _call_tools(
        self, user_id: str, calls: list[tuple[str, dict[str, Any]]], *, tolerant: bool = False
    ) -> list[ToolOutput]:
        """Execute tools inside the current operation's MCP session, refreshing once on 401."""
        scope = _current_scope.get()
        if scope is None or scope.user_id != user_id:
            async with self._session_scope(user_id):
                return await self._call_tools(user_id, calls, tolerant=tolerant)

        request_id = uuid.uuid4().hex[:12]
        retry_token: str | None = None
        for attempt in range(2):
            started = time.perf_counter()
            try:
                state = await self._ensure_session(
                    user_id, token=retry_token, replace=retry_token is not None
                )
                retry_token = None
                outputs = await self._run_tools(state, calls, tolerant=tolerant)
                elapsed = int((time.perf_counter() - started) * 1000)
                for output in outputs:
                    await self._log_call(
                        user_id=user_id,
                        tool=output.name,
                        status="error" if output.error else "ok",
                        latency_ms=elapsed,
                        error_code="MCP_TOOL_ERROR" if output.error else None,
                        request_id=request_id,
                    )
                return outputs
            except AppError as exc:
                elapsed = int((time.perf_counter() - started) * 1000)
                if exc.code == "RATE_LIMITED":
                    logger.warning("Swiggy MCP rate limited requests for user %s", user_id)
                if exc.code == "SWIGGY_AUTH_EXPIRED" and attempt == 0:
                    await self._close_active_session()
                    try:
                        retry_token = await get_valid_access_token(
                            self.session_factory,
                            self.settings,
                            user_id,
                            force_refresh=True,
                        )
                    except AppError as refresh_exc:
                        for name, _ in calls:
                            await self._log_call(
                                user_id=user_id,
                                tool=name,
                                status="error",
                                latency_ms=elapsed,
                                error_code=refresh_exc.code,
                                request_id=request_id,
                            )
                        raise refresh_exc from exc
                    continue
                for name, _ in calls:
                    await self._log_call(
                        user_id=user_id,
                        tool=name,
                        status="timeout" if exc.code == "MCP_TIMEOUT" else "error",
                        latency_ms=elapsed,
                        error_code=exc.code,
                        request_id=request_id,
                    )
                raise
            except Exception as exc:
                elapsed = int((time.perf_counter() - started) * 1000)
                for name, _ in calls:
                    await self._log_call(
                        user_id=user_id,
                        tool=name,
                        status="error",
                        latency_ms=elapsed,
                        error_code="MCP_UPSTREAM",
                        request_id=request_id,
                    )
                raise AppError(
                    "MCP_UPSTREAM",
                    "Swiggy MCP returned an error. Try again.",
                    502,
                    retryable=True,
                ) from exc
        raise AppError("MCP_UPSTREAM", "Swiggy MCP call failed.", 502, retryable=True)

    async def _call_tool(self, user_id: str, name: str, arguments: dict[str, Any]) -> Any:
        outputs = await self._call_tools(user_id, [(name, arguments)])
        output = outputs[0]
        if output.error:
            raise AppError("MCP_UPSTREAM", output.error[:200], 502, retryable=True)
        return output.data

    # ------------------------------------------------------------------ scalar helpers
    @staticmethod
    def _as_float(value: Any) -> float | None:
        if isinstance(value, bool):
            return None
        try:
            return float(value)
        except (TypeError, ValueError):
            return None

    @classmethod
    def _rupees(cls, value: Any) -> int | None:
        number = cls._as_float(value)
        return math.ceil(number) if number is not None and number >= 0 else None

    @classmethod
    def _as_int(cls, value: Any) -> int | None:
        number = cls._as_float(value)
        if number is None or not number.is_integer():
            return None
        return int(number)

    @classmethod
    def _text(cls, value: Any) -> str | None:
        if value is None or isinstance(value, (dict, list)):
            return None
        text = str(value).strip()
        return text or None

    @classmethod
    def _eta_minutes(cls, value: Any) -> int | None:
        if isinstance(value, bool):
            return None
        if isinstance(value, (int, float)):
            return math.ceil(value) if value > 0 else None
        if isinstance(value, str):
            matches = re.findall(r"\d+", value)
            if matches:
                minutes = int(matches[-1])
                return minutes or None
        return None

    @classmethod
    def _rating(cls, value: Any) -> float | None:
        number = cls._as_float(value)
        return number if number and number > 0 else None

    @staticmethod
    def _is_true(value: Any) -> bool:
        return value in (True, 1, "1", "true", "True", "yes")

    # ------------------------------------------------------------------ addresses
    @classmethod
    def _parse_addresses(cls, data: Any) -> list[dict[str, Any]]:
        root = data if isinstance(data, dict) else {}
        out: list[dict[str, Any]] = []
        for raw in root.get("addresses") or []:
            if not isinstance(raw, dict):
                continue
            address_id = cls._text(raw.get("id"))
            if not address_id:
                continue
            line = cls._text(raw.get("addressLine"))
            label = cls._text(raw.get("addressTag")) or cls._text(raw.get("addressCategory"))
            out.append(
                {
                    "id": address_id,
                    "label": label or line or "Saved address",
                    "line": line or label or "Swiggy saved address",
                    "raw": raw,
                }
            )
        return out

    @_uses_mcp_session
    async def addresses(self, user: Any) -> list[dict[str, Any]]:
        data = await self._call_tool(user.id, "get_addresses", {"page": 1, "pageSize": 10})
        return self._parse_addresses(data)

    async def _default_address(self, user: Any) -> dict[str, Any]:
        data = await self._call_tool(user.id, "get_addresses", {"page": 1, "pageSize": 10})
        addresses = self._parse_addresses(data)
        if not addresses:
            raise AppError("NO_ADDRESS", "Add a delivery address in Swiggy first.", 409)
        resolution = data.get("resolution") if isinstance(data, dict) else None
        default_id = self._text((resolution or {}).get("defaultAddressId"))
        if default_id:
            for address in addresses:
                if address["id"] == default_id:
                    return address
        return addresses[0]

    # ------------------------------------------------------------------ search parsing
    @classmethod
    def _restaurant_meta(cls, data: Any) -> dict[str, dict[str, Any]]:
        root = data if isinstance(data, dict) else {}
        meta: dict[str, dict[str, Any]] = {}
        for raw in root.get("restaurants") or []:
            if not isinstance(raw, dict):
                continue
            restaurant_id = cls._text(raw.get("id"))
            if not restaurant_id:
                continue
            name = cls._text(raw.get("name"))
            status = (cls._text(raw.get("availabilityStatus")) or "").upper()
            if not name or status != "OPEN":
                continue
            meta[restaurant_id] = {
                "id": restaurant_id,
                "name": name,
                "rating": cls._rating(raw.get("avgRating")),
                "eta": cls._eta_minutes(raw.get("deliveryTimeMinutes"))
                or cls._eta_minutes(raw.get("deliveryTimeRange")),
                "area": cls._text(raw.get("areaName")),
                "open": True,
            }
        return meta

    @staticmethod
    def _menu_items(data: Any) -> list[dict[str, Any]]:
        root = data if isinstance(data, dict) else {}
        items = root.get("items")
        return [item for item in items if isinstance(item, dict)] if isinstance(items, list) else []

    @classmethod
    def _cart_variants(cls, raw: dict[str, Any]) -> dict[str, Any] | None:
        """Return documented cart customization fields, or None when a default can't be chosen."""
        if not raw.get("hasVariants"):
            return {}
        variations = raw.get("variations")
        if isinstance(variations, list) and variations:
            options = [v for v in variations if isinstance(v, dict) and v.get("inStock") not in (0, False)]
            if not options:
                return None
            chosen = next((v for v in options if cls._is_true(v.get("default"))), options[0])
            variation_id = cls._text(chosen.get("id"))
            group_id = cls._text(chosen.get("groupId"))
            if not variation_id or not group_id:
                return None
            return {"variants": [{"variation_id": variation_id, "group_id": group_id}]}
        groups = raw.get("variantsV2")
        if isinstance(groups, list) and groups:
            selections: list[dict[str, str]] = []
            for group in groups:
                if not isinstance(group, dict):
                    continue
                group_id = cls._text(group.get("groupId"))
                options = [
                    v
                    for v in group.get("variations") or []
                    if isinstance(v, dict) and v.get("inStock") not in (0, False)
                ]
                if not group_id or not options:
                    return None
                chosen = next((v for v in options if cls._is_true(v.get("default"))), options[0])
                variation_id = cls._text(chosen.get("id"))
                if not variation_id:
                    return None
                selections.append({"groupId": group_id, "variationId": variation_id})
            return {"variantsV2": selections} if selections else None
        return None

    @classmethod
    def _candidate_from_menu_item(
        cls,
        raw: dict[str, Any],
        meta: dict[str, dict[str, Any]],
        address: dict[str, Any],
        *,
        source: str,
    ) -> MealCandidate | None:
        item_id = cls._text(raw.get("menu_item_id"))
        restaurant_id = cls._text(raw.get("restaurant_id"))
        item_name = cls._text(raw.get("name"))
        price = cls._rupees(raw.get("price"))
        if not item_id or not restaurant_id or not item_name or price is None or price <= 0:
            return None
        if raw.get("inStock") in (0, False):
            return None
        restaurant = meta.get(restaurant_id)
        if restaurant is None or not restaurant["open"]:
            return None
        eta = restaurant["eta"]
        if eta is None or eta <= 0:
            return None
        variants = cls._cart_variants(raw)
        if raw.get("hasVariants") and variants is None:
            return None
        is_veg = cls._is_true(raw.get("isVeg"))
        return MealCandidate(
            provider=cls.name,
            restaurant_id=restaurant_id,
            restaurant_name=cls._text(raw.get("restaurant_name")) or restaurant["name"],
            item_id=item_id,
            item_name=item_name,
            price=price,
            eta_min=eta,
            rating=cls._rating(raw.get("rating")) or restaurant["rating"],
            estimated_to_pay=None,
            diet="veg" if is_veg else "nonveg",
            deep_link=None,
            raw={
                "address_id": address["id"],
                "address_label": address["line"],
                "cart_variants": variants or {},
                "source": source,
            },
        )

    async def _meta_from_menus(
        self, user: Any, address_id: str, raw_items: list[dict[str, Any]]
    ) -> dict[str, dict[str, Any]]:
        """Fallback restaurant metadata when search_restaurants returned nothing usable."""
        ids: list[str] = []
        for raw in raw_items:
            restaurant_id = self._text(raw.get("restaurant_id"))
            if restaurant_id and restaurant_id not in ids:
                ids.append(restaurant_id)
        if not ids:
            return {}
        calls = [
            ("get_restaurant_menu", {"restaurantId": restaurant_id, "addressId": address_id})
            for restaurant_id in ids[:MAX_SCOPED_MENUS]
        ]
        outputs = await self._call_tools(user.id, calls, tolerant=True)
        meta: dict[str, dict[str, Any]] = {}
        for restaurant_id, output in zip(ids[:MAX_SCOPED_MENUS], outputs, strict=False):
            if output.error or not isinstance(output.data, dict):
                continue
            restaurant = output.data.get("restaurant") or {}
            name = self._text(restaurant.get("name"))
            if not name or not self._is_true(restaurant.get("isOpen")):
                continue
            meta[restaurant_id] = {
                "id": restaurant_id,
                "name": name,
                "rating": self._rating(restaurant.get("avgRating")),
                "eta": self._eta_minutes(restaurant.get("deliveryTime")),
                "area": self._text(restaurant.get("areaName")),
                "open": True,
            }
        return meta

    @staticmethod
    def _cart_payload(data: Any) -> dict[str, Any]:
        """Unwrap the extra `data` layer used by cart tools.

        Live Swiggy returns `{successful: true, data: null}` when the cart is empty, so a
        successful null payload normalizes to an empty cart instead of an unreadable response.
        """
        if not isinstance(data, dict):
            return {}
        if data.get("success") is False or data.get("successful") is False:
            return {}
        root = data
        payload = data
        while isinstance(payload.get("data"), dict):
            payload = payload["data"]
        if "data" in payload and payload.get("data") is None:
            succeeded = (
                root.get("successful") is True
                or root.get("statusCode") == 0
                or payload.get("successful") is True
                or payload.get("statusCode") == 0
            )
            return {"items": []} if succeeded else {}
        return payload

    @staticmethod
    def _cart_item(candidate: MealCandidate) -> dict[str, Any]:
        item: dict[str, Any] = {"menu_item_id": candidate.item_id, "quantity": 1}
        variants = candidate.raw.get("cart_variants") or {}
        item.update(variants)
        return item

    async def _flush_quote_cart(self, user_id: str, *, after_failure: bool) -> None:
        try:
            await self._call_tool(user_id, "flush_food_cart", {})
        except AppError as cleanup_error:
            if not after_failure:
                raise
            logger.error("Could not clear the temporary Swiggy quote cart after a failed quote.")
            raise AppError(
                "SWIGGY_CART_CLEANUP_FAILED",
                "Swiggy could not clear a temporary quote from your cart. Check your Swiggy cart before retrying.",
                502,
                retryable=True,
            ) from cleanup_error

    def _cart_has_quote(self, payload: dict[str, Any], item_id: str) -> bool:
        pricing = payload.get("pricing")
        items = payload.get("items")
        if not isinstance(pricing, dict) or not isinstance(items, list):
            return False
        if self._rupees(pricing.get("to_pay")) is None or self._rupees(pricing.get("item_total")) is None:
            return False
        return any(
            isinstance(raw, dict) and self._text(raw.get("menu_item_id")) == item_id
            for raw in items
        )

    def _quoted_candidates(
        self, candidates: list[MealCandidate], outputs: list[ToolOutput], max_price: int
    ) -> list[MealCandidate]:
        quoted: list[MealCandidate] = []
        priced = 0
        failures = 0
        for candidate, output in zip(candidates, outputs, strict=False):
            if output.error:
                failures += 1
                continue
            payload = self._cart_payload(output.data)
            pricing = payload.get("pricing")
            if not isinstance(pricing, dict):
                failures += 1
                continue
            to_pay = self._rupees(pricing.get("to_pay"))
            item_total = self._rupees(pricing.get("item_total"))
            if to_pay is None or item_total is None:
                failures += 1
                continue
            priced += 1
            if to_pay > max_price:
                continue
            candidate.price = item_total
            candidate.estimated_to_pay = to_pay
            candidate.raw["quoted_to_pay"] = to_pay
            candidate.raw["cart_id"] = self._text(payload.get("cart_id"))
            quoted.append(candidate)

        if not quoted and priced == 0 and failures:
            raise AppError(
                "MCP_UPSTREAM",
                "Swiggy didn't return cart totals for these meals. Try again.",
                502,
                retryable=True,
            )
        return quoted

    async def _quote_candidates(
        self, user: Any, address_id: str, candidates: list[MealCandidate], max_price: int
    ) -> list[MealCandidate]:
        """Build a real one-item cart per candidate and keep only verified in-budget totals."""
        existing = await self._call_tool(user.id, "get_food_cart", {"addressId": address_id})
        existing_payload = self._cart_payload(existing)
        existing_items = existing_payload.get("items")
        if not isinstance(existing_items, list):
            raise AppError(
                "MCP_UPSTREAM",
                "Swiggy couldn't verify your existing cart. Try again.",
                502,
                retryable=True,
            )
        if existing_items:
            raise AppError(
                "SWIGGY_CART_BUSY",
                "Your Swiggy cart already has items. Clear it in the Swiggy app, then refresh tonight's picks.",
                409,
            )

        calls = [
            (
                "update_food_cart",
                {
                    "restaurantId": candidate.restaurant_id,
                    "cartItems": [self._cart_item(candidate)],
                    "addressId": address_id,
                    "restaurantName": candidate.restaurant_name,
                    "cutleryOptIn": False,
                },
            )
            for candidate in candidates
        ]
        try:
            outputs = await self._call_tools(user.id, calls, tolerant=True)
        except Exception:
            await self._flush_quote_cart(user.id, after_failure=True)
            raise
        try:
            quoted = self._quoted_candidates(candidates, outputs, max_price)
        except Exception:
            await self._flush_quote_cart(user.id, after_failure=True)
            raise

        # Leave the connected account with an empty cart: quotes must not look like a user cart.
        await self._flush_quote_cart(user.id, after_failure=False)
        return quoted

    @_uses_mcp_session
    async def search_meals(self, user: Any, query: MealQuery) -> list[MealCandidate]:
        address = await self._default_address(user)
        address_id = address["id"]
        diet = query.diet.lower()
        queries = _QUERY_BY_DIET.get(diet, _QUERY_BY_DIET["any"])[:MAX_SEARCH_QUERIES]

        calls: list[tuple[str, dict[str, Any]]] = [
            ("search_restaurants", {"query": term, "addressId": address_id}) for term in queries
        ]
        for term in queries:
            args: dict[str, Any] = {"query": term, "addressId": address_id}
            if diet == "veg":
                args["vegFilter"] = 1
            calls.append(("search_menu", args))
        outputs = await self._call_tools(user.id, calls, tolerant=True)

        meta: dict[str, dict[str, Any]] = {}
        raw_items: list[dict[str, Any]] = []
        errors: list[str] = []
        for output in outputs:
            if output.error:
                errors.append(output.error)
                continue
            if output.name == "search_restaurants":
                meta.update(self._restaurant_meta(output.data))
            elif output.name == "search_menu":
                raw_items.extend(self._menu_items(output.data))

        if not meta and raw_items:
            meta = await self._meta_from_menus(user, address_id, raw_items)

        candidates: list[MealCandidate] = []
        for raw in raw_items:
            candidate = self._candidate_from_menu_item(raw, meta, address, source="search_menu")
            if candidate is not None:
                candidates.append(candidate)

        # Search often returns restaurants without dishes. Ask each open restaurant for a
        # cart-ready item when the first pass found fewer than three candidates.
        covered = {candidate.restaurant_id for candidate in candidates}
        missing = [
            restaurant_id
            for restaurant_id, info in meta.items()
            if info["open"] and restaurant_id not in covered
        ][:MAX_SCOPED_MENUS]
        if len(candidates) < 3 and missing and queries:
            scoped_calls: list[tuple[str, dict[str, Any]]] = []
            for restaurant_id in missing:
                args = {
                    "query": queries[0],
                    "addressId": address_id,
                    "restaurantIdOfAddedItem": restaurant_id,
                }
                if diet == "veg":
                    args["vegFilter"] = 1
                scoped_calls.append(("search_menu", args))
            scoped = await self._call_tools(user.id, scoped_calls, tolerant=True)
            for output in scoped:
                if output.error:
                    continue
                for raw in self._menu_items(output.data):
                    candidate = self._candidate_from_menu_item(
                        raw, meta, address, source="search_menu_scoped"
                    )
                    if candidate is not None:
                        candidates.append(candidate)

        best: dict[tuple[str, str], MealCandidate] = {}
        for candidate in candidates:
            key = (candidate.restaurant_id, candidate.item_id)
            if key not in best or candidate.price < best[key].price:
                best[key] = candidate
        pool = list(best.values())

        budget = min(query.max_price, CART_CAP_RUPEES)
        latest_eta = max(0, query.window_minutes - ETA_BUFFER_MINUTES)
        pool = [
            candidate
            for candidate in pool
            if candidate.price <= budget and candidate.eta_min <= latest_eta
        ]
        # Plain items are cheaper to verify and less likely to fail a variant update.
        pool.sort(key=lambda candidate: (bool(candidate.raw.get("cart_variants")), candidate.price, candidate.eta_min))

        if not pool:
            if not any(info["open"] for info in meta.values()) and not candidates:
                raise AppError(
                    "NO_OPEN_RESTAURANTS",
                    "No open Swiggy restaurants deliver to your saved address right now.",
                    409,
                )
            if errors and not candidates:
                unavailable = [
                    error for error in errors if "does not provide the required" in error
                ]
                if unavailable:
                    raise AppError(
                        "MCP_CAPABILITY_UNAVAILABLE",
                        " ".join(dict.fromkeys(unavailable)),
                        502,
                    )
                raise AppError(
                    "MCP_UPSTREAM",
                    "Swiggy search returned no usable results. Try again.",
                    502,
                    retryable=True,
                )
            raise AppError(
                "NO_MEALS_IN_BUDGET",
                f"No live Swiggy meals fit your ₹{budget} all-in budget right now.",
                409,
            )

        quoted = await self._quote_candidates(
            user, address_id, pool[:MAX_QUOTE_CANDIDATES], budget
        )
        if not quoted:
            raise AppError(
                "NO_MEALS_IN_BUDGET",
                f"No live Swiggy meals fit your ₹{budget} all-in budget right now.",
                409,
            )
        return quoted

    # ------------------------------------------------------------------ cart / order
    @_uses_mcp_session
    async def build_cart(self, user: Any, candidate: MealCandidate) -> Cart:
        address_id = self._text(candidate.raw.get("address_id"))
        if not address_id:
            address = await self._default_address(user)
            address_id = address["id"]
            address_label = address["line"]
        else:
            address_label = self._text(candidate.raw.get("address_label")) or "Swiggy saved address"

        existing = await self._call_tool(user.id, "get_food_cart", {"addressId": address_id})
        existing_items = self._cart_payload(existing).get("items")
        if not isinstance(existing_items, list):
            raise AppError(
                "MCP_UPSTREAM",
                "Swiggy couldn't verify your existing cart. Try again.",
                502,
                retryable=True,
            )
        if existing_items:
            raise AppError(
                "SWIGGY_CART_BUSY",
                "Your Swiggy cart already has items. Clear it in the Swiggy app, then try again.",
                409,
            )

        update_data = await self._call_tool(
            user.id,
            "update_food_cart",
            {
                "restaurantId": candidate.restaurant_id,
                "cartItems": [self._cart_item(candidate)],
                "addressId": address_id,
                "restaurantName": candidate.restaurant_name,
                "cutleryOptIn": False,
            },
        )
        data = update_data
        payload = self._cart_payload(update_data)
        if not self._cart_has_quote(payload, candidate.item_id):
            data = await self._call_tool(
                user.id,
                "get_food_cart",
                {"addressId": address_id, "restaurantName": candidate.restaurant_name},
            )
            payload = self._cart_payload(data)
        pricing = payload.get("pricing")
        if not isinstance(pricing, dict):
            raise AppError(
                "MCP_UPSTREAM",
                "Swiggy didn't return the current cart total. Try again.",
                502,
                retryable=True,
            )

        to_pay = self._rupees(pricing.get("to_pay"))
        item_total = self._rupees(pricing.get("item_total"))
        if to_pay is None or item_total is None:
            raise AppError("MCP_UPSTREAM", "Swiggy didn't return a cart total. Try again.", 502, retryable=True)
        delivery_fee = self._rupees(pricing.get("delivery_charge"))
        taxes = self._rupees(pricing.get("taxes_and_charges"))

        cart_items: list[CartLine] = []
        actual_items = payload.get("items")
        if not isinstance(actual_items, list) or not actual_items:
            raise AppError("MCP_UPSTREAM", "Swiggy didn't return the selected cart item.", 502, retryable=True)
        selected_items = [
            raw for raw in actual_items
            if isinstance(raw, dict) and self._text(raw.get("menu_item_id")) == candidate.item_id
        ]
        if len(selected_items) != 1 or len(actual_items) != 1:
            raise AppError(
                "SWIGGY_CART_CHANGED",
                "Swiggy's cart doesn't match the selected menu item. Refresh tonight's picks.",
                409,
            )
        for raw in selected_items:
            name = self._text(raw.get("name"))
            qty = self._as_int(raw.get("quantity"))
            unit_price = self._rupees(raw.get("final_price"))
            if unit_price is None:
                line_total = self._rupees(raw.get("total")) or self._rupees(raw.get("subtotal"))
                unit_price = math.ceil(line_total / qty) if line_total is not None and qty else None
            if not name or qty != 1 or unit_price is None:
                raise AppError(
                    "MCP_UPSTREAM",
                    "Swiggy didn't return one selected item with a valid name, quantity, and price.",
                    502,
                    retryable=True,
                )
            cart_items.append(CartLine(name=name, qty=qty, price=unit_price))

        restaurant = payload.get("restaurant") if isinstance(payload.get("restaurant"), dict) else {}
        restaurant_name = self._text(restaurant.get("name")) or candidate.restaurant_name
        cart_id = self._text(payload.get("cart_id"))
        return Cart(
            provider=self.name,
            restaurant_id=candidate.restaurant_id,
            restaurant_name=restaurant_name,
            items=cart_items,
            item_total=item_total,
            delivery_fee=delivery_fee,
            taxes=taxes,
            to_pay=to_pay,
            eta_min=candidate.eta_min,
            address_label=address_label,
            deep_link=candidate.deep_link,
            raw={
                "address_id": address_id,
                "address_label": address_label,
                "cart_id": cart_id,
                "item_id": candidate.item_id,
                "restaurant_id": candidate.restaurant_id,
                "cart_items": [
                    {
                        "menu_item_id": self._text(raw.get("menu_item_id")),
                        "quantity": self._as_int(raw.get("quantity")),
                    }
                    for raw in selected_items
                ],
                "cart_variants": candidate.raw.get("cart_variants") or {},
                "quoted_to_pay": candidate.estimated_to_pay,
                "available_payment_methods": data.get("availablePaymentMethods")
                if isinstance(data, dict)
                else None,
            },
        )

    async def _verify_cart_before_order(self, user: Any, cart: Cart, address_id: str) -> None:
        data = await self._call_tool(user.id, "get_food_cart", {"addressId": address_id})
        payload = self._cart_payload(data)
        pricing = payload.get("pricing")
        actual_items = payload.get("items")
        if not isinstance(pricing, dict) or not isinstance(actual_items, list):
            raise AppError(
                "MCP_UPSTREAM",
                "Swiggy couldn't verify the current cart before checkout.",
                502,
                retryable=True,
            )
        actual_total = self._rupees(pricing.get("to_pay"))
        actual_item_total = self._rupees(pricing.get("item_total"))
        actual_delivery_fee = self._rupees(pricing.get("delivery_charge"))
        actual_taxes = self._rupees(pricing.get("taxes_and_charges"))
        expected_items = cart.raw.get("cart_items")
        actual_lines = [
            {
                "menu_item_id": self._text(item.get("menu_item_id")),
                "quantity": self._as_int(item.get("quantity")),
            }
            for item in actual_items
            if isinstance(item, dict)
        ]
        restaurant = payload.get("restaurant")
        actual_restaurant_id = (
            self._text(restaurant.get("id")) if isinstance(restaurant, dict) else None
        )
        if (
            actual_total != cart.to_pay
            or actual_item_total != cart.item_total
            or (
                cart.delivery_fee is not None
                and actual_delivery_fee != cart.delivery_fee
            )
            or (cart.taxes is not None and actual_taxes != cart.taxes)
            or actual_lines != expected_items
            or (
                actual_restaurant_id is not None
                and actual_restaurant_id != cart.restaurant_id
            )
        ):
            raise AppError(
                "SWIGGY_CART_CHANGED",
                "Your Swiggy cart or its total changed. Review the cart again before ordering.",
                409,
            )

    async def _cod_method(self, user: Any, address_id: str) -> str:
        data = await self._call_tool(user.id, "get_payment_options", {"addressId": address_id})
        if isinstance(data, dict):
            cod = data.get("cod")
            if isinstance(cod, dict) and cod.get("available") and self._text(cod.get("id")):
                return str(cod["id"])
            for method in data.get("allMethods") or []:
                if not isinstance(method, dict):
                    continue
                label = " ".join(
                    str(method.get(key) or "") for key in ("id", "displayName", "groupName")
                ).lower()
                if ("cash" in label or "cod" in label) and self._text(method.get("id")):
                    return str(method["id"])
        raise AppError(
            "PAYMENT_UNAVAILABLE",
            "Cash on Delivery isn't available for this Swiggy cart. Try again later.",
            409,
        )

    @_uses_mcp_session
    async def place_order(
        self, user: Any, cart: Cart, payment_method: str, reference: str
    ) -> PlacedOrder:
        address_id = self._text(cart.raw.get("address_id"))
        if not address_id:
            address_id = (await self._default_address(user))["id"]
        await self._verify_cart_before_order(user, cart, address_id)
        method = await self._cod_method(user, address_id)
        data = await self._call_tool(
            user.id,
            "place_food_order",
            {"addressId": address_id, "paymentMethod": method},
        )
        if not isinstance(data, dict):
            raise AppError(
                "MCP_UPSTREAM",
                "Swiggy didn't confirm an order id. Check Activity before retrying.",
                502,
                retryable=True,
            )
        order_id = self._text(data.get("orderId"))
        status = self._text(data.get("status")) or ""
        normalized = (self._text(data.get("normalizedStatus")) or "").lower()
        if status.lower() in {"failed", "failure", "cancelled", "canceled", "rejected", "error"}:
            raise AppError(
                "ORDER_NOT_CONFIRMED",
                "Swiggy didn't confirm the order. Check Activity before trying again.",
                502,
                retryable=True,
            )
        if normalized == "pending" or status.upper() == "PENDING_PAYMENT":
            raise AppError(
                "PAYMENT_PENDING",
                "Swiggy is waiting for payment. Complete it in the Swiggy app, then check Activity.",
                409,
                retryable=True,
            )
        if normalized not in {"success", "confirmed", "placed", "accepted", "order_placed"} and status.upper() not in {
            "CONFIRMED",
            "PLACED",
            "ACCEPTED",
        }:
            raise AppError(
                "ORDER_NOT_CONFIRMED",
                "Swiggy didn't confirm the order. Check Activity before trying again.",
                502,
                retryable=True,
            )
        if not order_id:
            raise AppError(
                "MCP_UPSTREAM",
                "Swiggy didn't confirm an order id. Check Activity before retrying.",
                502,
                retryable=True,
            )
        return PlacedOrder(
            provider=self.name,
            provider_order_id=order_id,
            status=(normalized or status).lower(),
            raw={
                "response": data,
                "reference": reference,
                "payment_method": method,
                "total_amount": self._rupees(data.get("totalAmount")),
                "estimated_delivery": self._text(data.get("estimatedDelivery")),
            },
        )

    @_uses_mcp_session
    async def recover_order(
        self, user: Any, reference: str, cart: Cart | None = None
    ) -> PlacedOrder | None:
        """After an ambiguous timeout, look for the order instead of placing it again."""
        try:
            address = await self._default_address(user)
            data = await self._call_tool(
                user.id,
                "get_food_orders",
                {"addressId": address["id"], "activeOnly": True, "orderCount": 15},
            )
        except AppError:
            return None
        root = data if isinstance(data, dict) else {}
        orders = root.get("orders")
        if not isinstance(orders, list):
            return None
        for raw in orders:
            if not isinstance(raw, dict):
                continue
            order_status = (self._text(raw.get("orderStatus")) or "").lower()
            if order_status in {"failed", "cancelled", "canceled", "rejected"}:
                continue
            if cart is not None:
                restaurant_id = self._text(raw.get("restaurantId"))
                if restaurant_id and cart.restaurant_id and restaurant_id != cart.restaurant_id:
                    continue
                total = self._rupees(raw.get("orderTotal"))
                if total is None or abs(total - cart.to_pay) > 2:
                    continue
            order_id = self._text(raw.get("orderId"))
            if not order_id:
                continue
            return PlacedOrder(
                provider=self.name,
                provider_order_id=order_id,
                status=order_status or "placed",
                raw={"recovered": True, "order": raw, "reference": reference},
            )
        return None

    @_uses_mcp_session
    async def order_status(self, user: Any, provider_order_id: str) -> dict[str, Any] | None:
        try:
            data = await self._call_tool(user.id, "track_food_order", {"orderId": provider_order_id})
        except AppError:
            return None
        root = data if isinstance(data, dict) else {}
        orders = root.get("orders")
        if isinstance(orders, list):
            match = next(
                (
                    order
                    for order in orders
                    if isinstance(order, dict) and self._text(order.get("orderId")) == provider_order_id
                ),
                orders[0] if orders and isinstance(orders[0], dict) else None,
            )
            if isinstance(match, dict):
                return {
                    "order_id": provider_order_id,
                    "status": (self._text(match.get("orderStatus")) or "preparing").lower(),
                    "eta_text": self._text(match.get("etaText")),
                }
        return {
            "order_id": provider_order_id,
            "status": (self._text(root.get("orderStatus")) or "preparing").lower(),
            "eta_text": self._text(root.get("etaText")),
        }
