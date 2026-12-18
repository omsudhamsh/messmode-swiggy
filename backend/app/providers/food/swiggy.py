from __future__ import annotations

import asyncio
import json
import logging
import time
import uuid
from typing import Any

from app.core.config import Settings
from app.core.errors import AppError
from app.providers.food.base import Cart, CartLine, MealCandidate, MealQuery, PlacedOrder
from app.services.swiggy_oauth import get_valid_access_token

logger = logging.getLogger(__name__)

MCP_TIMEOUT_SECONDS = 8.0
_QUERY_BY_DIET = {
    "veg": ["veg thali", "veg meals"],
    "nonveg": ["chicken biryani", "rolls"],
    "any": ["veg thali", "biryani", "rolls", "curd rice"],
}


class SwiggyFoodProvider:
    """Swiggy Food MCP adapter (Streamable HTTP, OAuth 2.1 bearer tokens).

    The tool argument/response shapes below follow Swiggy's documented tool names and are parsed
    defensively because the live schema is only visible with Builders Club access. Verify against
    staging with `scripts/mcp_smoke.py` before the real-order demo; the mock provider stays the
    default so a schema shift never blocks the student journey.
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
    def _looks_like_auth_error(text: str) -> bool:
        lowered = text.lower()
        return any(token in lowered for token in ("401", "unauthorized", "-32001", "token expired", "invalid token"))

    async def _run_batch(self, token: str, calls: list[tuple[str, dict[str, Any]]]) -> list[Any]:
        ClientSession, create_http, streamable = self._sdk()
        outputs: list[Any] = []
        headers = {"Authorization": f"Bearer {token}", "Accept": "application/json, text/event-stream"}

        async def _work() -> list[Any]:
            http_client = create_http(headers=headers, timeout=None)
            async with (
                http_client,
                streamable(self.settings.swiggy_mcp_url, http_client=http_client) as (read_stream, write_stream),
                ClientSession(read_stream, write_stream) as session,
            ):
                await session.initialize()
                for name, args in calls:
                    result = await session.call_tool(name, args)
                    is_error = bool(getattr(result, "is_error", False) or getattr(result, "isError", False))
                    if is_error:
                        message = json.dumps(self._parse_result(result), default=str)
                        raise RuntimeError(f"{name}: {message[:300]}")
                    outputs.append(self._parse_result(result))
            return outputs

        try:
            async with asyncio.timeout(MCP_TIMEOUT_SECONDS * 2):
                return await _work()
        except TimeoutError as exc:
            raise AppError("MCP_TIMEOUT", "Swiggy is taking too long — try again.", 504, retryable=True) from exc

    async def _call_tools(self, user_id: str, calls: list[tuple[str, dict[str, Any]]]) -> list[Any]:
        """Execute one or more MCP tools inside a single session, refreshing once on 401."""
        request_id = uuid.uuid4().hex[:12]

        try:
            token = await get_valid_access_token(self.session_factory, self.settings, user_id)
        except AppError as exc:
            await self._log_call(
                user_id=user_id,
                tool=calls[0][0] if calls else "unknown",
                status="error",
                latency_ms=0,
                error_code=exc.code,
                request_id=request_id,
            )
            raise

        for attempt in range(2):
            started = time.perf_counter()
            try:
                outputs = await self._run_batch(token, calls)
                elapsed = int((time.perf_counter() - started) * 1000)
                for name, _ in calls:
                    await self._log_call(
                        user_id=user_id,
                        tool=name,
                        status="ok",
                        latency_ms=elapsed,
                        error_code=None,
                        request_id=request_id,
                    )
                return outputs
            except AppError as exc:
                elapsed = int((time.perf_counter() - started) * 1000)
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
                message = str(exc)
                auth_error = self._looks_like_auth_error(message)
                if auth_error and attempt == 0:
                    try:
                        token = await get_valid_access_token(
                            self.session_factory, self.settings, user_id, force_refresh=True
                        )
                        continue
                    except AppError as refresh_exc:
                        await self._log_call(
                            user_id=user_id,
                            tool=calls[0][0] if calls else "unknown",
                            status="error",
                            latency_ms=int((time.perf_counter() - started) * 1000),
                            error_code=refresh_exc.code,
                            request_id=request_id,
                        )
                        raise refresh_exc
                code = "SWIGGY_AUTH_EXPIRED" if auth_error else "MCP_UPSTREAM"
                status_code = 401 if auth_error else 502
                for name, _ in calls:
                    await self._log_call(
                        user_id=user_id,
                        tool=name,
                        status="error",
                        latency_ms=elapsed,
                        error_code=code,
                        request_id=request_id,
                    )
                if auth_error:
                    raise AppError(
                        "SWIGGY_AUTH_EXPIRED", "Swiggy sign-in expired. Reconnect Swiggy.", status_code
                    ) from exc
                raise AppError(
                    "MCP_UPSTREAM", "Swiggy MCP returned an error. Try again.", status_code, retryable=True
                ) from exc
        raise AppError("MCP_UPSTREAM", "Swiggy MCP call failed.", 502, retryable=True)

    async def _call_tool(self, user_id: str, name: str, arguments: dict[str, Any]) -> Any:
        outputs = await self._call_tools(user_id, [(name, arguments)])
        return outputs[0]

    # ------------------------------------------------------------------ response parsing helpers
    @staticmethod
    def _find(obj: Any, keys: list[str]) -> Any:
        normalized = {k.lower().replace("_", "").replace("-", "") for k in keys}
        if isinstance(obj, dict):
            for key, value in obj.items():
                if str(key).lower().replace("_", "").replace("-", "") in normalized and value is not None:
                    return value
            for value in obj.values():
                found = SwiggyFoodProvider._find(value, keys)
                if found is not None:
                    return found
        elif isinstance(obj, list):
            for value in obj:
                found = SwiggyFoodProvider._find(value, keys)
                if found is not None:
                    return found
        return None

    @classmethod
    def _money(cls, obj: Any, keys: list[str]) -> int | None:
        value = cls._find(obj, keys)
        try:
            number = float(value)
        except (TypeError, ValueError):
            return None
        if number > 5000:  # paise values
            number = number / 100
        return round(number)

    @classmethod
    def _int(cls, obj: Any, keys: list[str]) -> int | None:
        value = cls._find(obj, keys)
        try:
            return round(float(value))
        except (TypeError, ValueError):
            return None

    @classmethod
    def _str(cls, obj: Any, keys: list[str]) -> str | None:
        value = cls._find(obj, keys)
        if value is None or isinstance(value, (dict, list)):
            return None
        text = str(value).strip()
        return text or None

    @classmethod
    def _deep_link(cls, obj: Any) -> str | None:
        for key in ("deepLink", "deep_link", "webUrl", "web_url", "orderUrl", "url"):
            value = cls._find(obj, [key])
            if isinstance(value, str) and value.startswith("http"):
                return value[:500]
        return None

    # ------------------------------------------------------------------ addresses
    async def addresses(self, user: Any) -> list[dict[str, Any]]:
        data = await self._call_tool(user.id, "get_addresses", {})
        raw_list = self._find(data, ["addresses", "addressList", "savedAddresses", "items"])
        if not isinstance(raw_list, list):
            raw_list = data if isinstance(data, list) else []
        out: list[dict[str, Any]] = []
        for raw in raw_list:
            if not isinstance(raw, dict):
                continue
            address_id = self._str(raw, ["id", "addressId", "address_id"])
            if not address_id:
                continue
            label = self._str(raw, ["label", "tag", "type", "name"]) or "Saved address"
            out.append({"id": address_id, "label": label, "raw": raw})
        return out

    async def _default_address(self, user: Any) -> dict[str, Any]:
        addresses = await self.addresses(user)
        if not addresses:
            raise AppError("NO_ADDRESS", "Add a delivery address in Swiggy first.", 409)
        for address in addresses:
            if address["raw"].get("isDefault") or address["raw"].get("default"):
                return address
        return addresses[0]

    # ------------------------------------------------------------------ search
    def _candidate_from_raw(
        self, raw: dict[str, Any], *, restaurant: dict[str, Any] | None, address_id: str
    ) -> MealCandidate | None:
        hint = restaurant or {}
        restaurant_id = self._str(raw, ["restaurantId", "restaurant_id", "resId"]) or self._str(
            hint, ["restaurantId", "restaurant_id", "id", "resId"]
        )
        restaurant_name = self._str(raw, ["restaurantName", "restaurant_name", "resName"]) or self._str(
            hint, ["name", "restaurantName", "restaurant_name"]
        )
        item_id = self._str(raw, ["itemId", "item_id", "dishId", "menuItemId", "id"])
        item_name = self._str(raw, ["name", "itemName", "item_name", "title", "dishName"])
        price = self._money(raw, ["price", "finalPrice", "discountedPrice", "sellingPrice", "offerPrice", "amount"])
        if not restaurant_id or not item_id or not item_name:
            return None
        if price is None or price <= 0:
            return None
        eta = self._int(
            raw, ["eta", "etaMinutes", "deliveryTime", "deliveryTimeMinutes", "deliveryTimeMin"]
        ) or self._int(
            hint, ["eta", "etaMinutes", "deliveryTime", "deliveryTimeMinutes", "avgDeliveryTime"]
        )
        if eta is None or eta <= 0:
            return None
        rating = self._find(raw, ["rating", "avgRating", "averageRating"]) or self._find(
            hint, ["rating", "avgRating", "averageRating"]
        )
        estimated_to_pay = self._money(
            raw, ["toPay", "totalToPay", "payableAmount", "grandTotal", "totalWithFees"]
        )
        try:
            rating_value = float(rating)
        except (TypeError, ValueError):
            rating_value = 0.0
        veg = self._find(raw, ["isVeg", "veg", "pureVeg"])
        diet = "veg" if veg in (True, 1, "1", "true", "veg") else "unknown"
        return MealCandidate(
            provider=self.name,
            restaurant_id=str(restaurant_id),
            restaurant_name=str(restaurant_name or "Swiggy restaurant"),
            item_id=str(item_id),
            item_name=str(item_name),
            price=int(price),
            eta_min=int(eta),
            rating=rating_value,
            estimated_to_pay=estimated_to_pay,
            diet=diet,
            deep_link=self._deep_link(raw),
            raw={"address_id": address_id, "source": "swiggy_mcp"},
        )

    async def search_meals(self, user: Any, query: MealQuery) -> list[MealCandidate]:
        address = await self._default_address(user)
        address_id = address["id"]
        queries = _QUERY_BY_DIET.get(query.diet, _QUERY_BY_DIET["any"])
        search_queries = queries[:2]

        calls: list[tuple[str, dict[str, Any]]] = [
            ("search_menu", {"addressId": address_id, "query": q, "queryType": "DISH"}) for q in search_queries
        ]
        results = await self._call_tools(user.id, calls)

        candidates: list[MealCandidate] = []
        restaurant_ids: list[str] = []
        for data in results:
            restaurants = self._find(data, ["restaurants", "restaurantList", "resList"])
            if isinstance(restaurants, list):
                for rest in restaurants:
                    if not isinstance(rest, dict):
                        continue
                    items = self._find(rest, ["items", "dishes", "menuItems", "bestDishes"])
                    if isinstance(items, list):
                        for item in items:
                            if isinstance(item, dict):
                                cand = self._candidate_from_raw(item, restaurant=rest, address_id=address_id)
                                if cand:
                                    candidates.append(cand)
                    rid = self._str(rest, ["restaurantId", "restaurant_id", "id", "resId"])
                    if rid and rid not in restaurant_ids:
                        restaurant_ids.append(rid)
            flat_items = self._find(data, ["items", "dishes", "menuItems"])
            if isinstance(flat_items, list):
                for item in flat_items:
                    if isinstance(item, dict):
                        cand = self._candidate_from_raw(item, restaurant=None, address_id=address_id)
                        if cand:
                            candidates.append(cand)

        # Enrich with full menus when search returned restaurants but few priced dishes.
        if len(candidates) < 3 and restaurant_ids:
            menu_calls = [
                ("get_restaurant_menu", {"restaurantId": rid, "addressId": address_id})
                for rid in restaurant_ids[:4]
            ]
            try:
                menus = await self._call_tools(user.id, menu_calls)
            except AppError:
                menus = []
            for rid, menu in zip(restaurant_ids[:4], menus, strict=False):
                categories = self._find(menu, ["categories", "menu", "menus", "items"])
                blocks: list[Any] = categories if isinstance(categories, list) else [menu]
                for block in blocks:
                    items = self._find(block, ["items", "dishes", "menuItems"]) if isinstance(block, dict) else None
                    if not isinstance(items, list) and isinstance(block, list):
                        items = block
                    for item in items or []:
                        if not isinstance(item, dict):
                            continue
                        hint = {"restaurantId": rid, "name": self._str(menu, ["restaurantName", "name"])}
                        cand = self._candidate_from_raw(item, restaurant=hint, address_id=address_id)
                        if cand:
                            candidates.append(cand)

        # Dedupe by (restaurant, item); keep the cheapest listing.
        best: dict[tuple[str, str], MealCandidate] = {}
        for cand in candidates:
            key = (cand.restaurant_id, cand.item_id)
            if key not in best or cand.price < best[key].price:
                best[key] = cand
        return list(best.values())

    # ------------------------------------------------------------------ cart / order
    async def build_cart(self, user: Any, candidate: MealCandidate) -> Cart:
        address_id = str(candidate.raw.get("address_id") or "")
        if not address_id:
            address_id = (await self._default_address(user))["id"]
        restaurant_id = candidate.restaurant_id

        await self._call_tool(
            user.id,
            "update_food_cart",
            {
                "restaurantId": restaurant_id,
                "addressId": address_id,
                "items": [{"itemId": candidate.item_id, "quantity": 1}],
            },
        )
        data = await self._call_tool(user.id, "get_food_cart", {"restaurantId": restaurant_id, "addressId": address_id})
        cart_obj = self._find(data, ["cart"]) if isinstance(self._find(data, ["cart"]), dict) else data

        to_pay = self._money(cart_obj, ["toPay", "totalToPay", "payableAmount", "grandTotal", "total"])
        item_total = self._money(cart_obj, ["itemTotal", "itemsTotal", "subtotal", "itemSubtotal"])
        delivery_fee = self._money(cart_obj, ["deliveryFee", "deliveryCharge", "deliveryFeeAmount"])
        taxes = self._money(cart_obj, ["taxes", "tax", "gst", "totalTaxes", "taxAmount"])
        if to_pay is None and item_total is not None:
            to_pay = item_total + (delivery_fee or 0) + (taxes or 0)
        if to_pay is None:
            raise AppError("MCP_UPSTREAM", "Swiggy didn't return cart totals. Try again.", 502, retryable=True)
        if item_total is None:
            item_total = candidate.price
        delivery_fee = delivery_fee or 0
        taxes = taxes or 0

        cart_items: list[CartLine] = []
        raw_items = self._find(cart_obj, ["items", "cartItems"])
        if isinstance(raw_items, list):
            for raw in raw_items:
                if not isinstance(raw, dict):
                    continue
                name = self._str(raw, ["name", "itemName", "title"]) or candidate.item_name
                qty = self._int(raw, ["quantity", "qty", "count"]) or 1
                price = self._money(raw, ["price", "finalPrice", "unitPrice", "amount"]) or candidate.price
                cart_items.append(CartLine(name=name, qty=qty, price=price))
        if not cart_items:
            cart_items = [CartLine(name=candidate.item_name, qty=1, price=candidate.price)]

        eta_min = (
            self._int(cart_obj, ["eta", "etaMinutes", "deliveryTime", "deliveryTimeMinutes", "etaMin"])
            or candidate.eta_min
        )
        restaurant_name = self._str(cart_obj, ["restaurantName", "resName", "name"]) or candidate.restaurant_name
        address_label = (
            self._str(cart_obj, ["addressLabel", "address", "deliveryAddress"])
            or "Swiggy saved address"
        )
        cart_id = self._str(cart_obj, ["cartId", "cart_id"])
        return Cart(
            provider=self.name,
            restaurant_id=restaurant_id,
            restaurant_name=restaurant_name,
            items=cart_items,
            item_total=item_total,
            delivery_fee=delivery_fee,
            taxes=taxes,
            to_pay=to_pay,
            eta_min=eta_min,
            address_label=address_label,
            deep_link=candidate.deep_link,
            raw={
                "address_id": address_id,
                "cart_id": cart_id,
                "item_id": candidate.item_id,
                "address_label": address_label,
            },
        )

    async def place_order(
        self, user: Any, cart: Cart, payment_method: str, reference: str
    ) -> PlacedOrder:
        address_id = str(cart.raw.get("address_id") or "")
        arguments: dict[str, Any] = {
            "restaurantId": cart.restaurant_id,
            "addressId": address_id,
            "paymentMethod": "Cash",  # COD is the only method offered in v1
            "items": [{"itemId": cart.raw.get("item_id") or i.name, "quantity": i.qty} for i in cart.items],
            "reference": reference,
        }
        if cart.raw.get("cart_id"):
            arguments["cartId"] = cart.raw["cart_id"]
        data = await self._call_tool(user.id, "place_food_order", arguments)
        order_id = self._str(data, ["orderId", "order_id", "id"])
        if not order_id:
            raise AppError(
                "MCP_UPSTREAM",
                "Swiggy didn't confirm an order id. Check Activity before retrying.",
                502,
                retryable=True,
            )
        status = (self._str(data, ["status", "orderStatus"]) or "placed").lower()
        return PlacedOrder(
            provider=self.name,
            provider_order_id=order_id,
            status=status,
            raw={"response": data, "reference": reference},
        )

    async def recover_order(self, user: Any, reference: str) -> PlacedOrder | None:
        """After an ambiguous 5xx/timeout, check get_food_orders before allowing another placement."""
        try:
            data = await self._call_tool(user.id, "get_food_orders", {})
        except AppError:
            return None
        raw_orders = self._find(data, ["orders", "orderList", "items"])
        if not isinstance(raw_orders, list):
            raw_orders = data if isinstance(data, list) else []
        for raw in raw_orders[:10]:
            if not isinstance(raw, dict):
                continue
            order_id = self._str(raw, ["orderId", "order_id", "id"])
            ref_value = self._str(raw, ["reference", "clientReference", "merchantReference"])
            if order_id and ref_value == reference:
                return PlacedOrder(
                    provider=self.name,
                    provider_order_id=order_id,
                    status=(self._str(raw, ["status", "orderStatus"]) or "placed").lower(),
                    raw={"recovered": True, "order": raw},
                )
        return None

    async def order_status(self, user: Any, provider_order_id: str) -> dict[str, Any] | None:
        try:
            data = await self._call_tool(user.id, "track_food_order", {"orderId": provider_order_id})
        except AppError:
            return None
        status = self._str(data, ["status", "orderStatus", "state"]) or "preparing"
        eta_text = self._str(data, ["etaText", "etaString", "deliveryTimeText", "eta", "deliveryTime"])
        return {"order_id": provider_order_id, "status": status.lower(), "eta_text": eta_text}
