"""Genie calls the Twiggy MCP tools in process, through the same server object that serves /mcp.

On top of the server's own guardrails, the runner adds the conversation's
constraints (allergens and diet the user mentioned in chat, a price ceiling)
so they are enforced in code even if the planner forgets them.
"""

import json
import time
from dataclasses import dataclass, field
from typing import Any

from mcp.server.mcpserver.exceptions import ToolError

from ..mcp_server import Caller, current_caller, mcp

AGENT_TOOLS = (
    "search_restaurants",
    "get_menu",
    "add_to_cart",
    "update_cart_item",
    "view_cart",
    "track_order",
    "cancel_order",
)


@dataclass
class ToolCall:
    name: str
    args: dict
    ok: bool
    result: Any
    ms: int


@dataclass
class ToolRunner:
    user_id: int
    allergens: tuple[str, ...] = ()
    diet: str | None = None
    max_total: int | None = None
    calls: list[ToolCall] = field(default_factory=list)

    async def call(self, name: str, args: dict | None = None) -> tuple[bool, Any]:
        args = {k: v for k, v in (args or {}).items() if v is not None}
        started = time.perf_counter()
        token = current_caller.set(Caller(user_id=self.user_id, extra_allergens=self.allergens, diet=self.diet))
        try:
            guarded = name in ("add_to_cart", "update_cart_item") and self.max_total is not None
            before = (await self._invoke("view_cart", {}))[1] if guarded else None
            ok, result = await self._invoke(name, args)
            if ok and guarded:
                ok, result = await self._enforce_ceiling(args, before, result)
        finally:
            current_caller.reset(token)
        self.calls.append(ToolCall(name, args, ok, result, round((time.perf_counter() - started) * 1000)))
        return ok, result

    async def _invoke(self, name: str, args: dict) -> tuple[bool, Any]:
        try:
            res = await mcp.call_tool(name, args)
        except ToolError as exc:
            return False, str(exc)
        if getattr(res, "is_error", False):
            text = " ".join(getattr(c, "text", "") for c in res.content)
            return False, text or "tool error"
        if res.structured_content is not None:
            data = res.structured_content
            if isinstance(data, dict) and set(data) == {"result"}:
                data = data["result"]
            return True, data
        text = " ".join(getattr(c, "text", "") for c in res.content)
        try:
            return True, json.loads(text)
        except ValueError:
            return True, text

    async def _enforce_ceiling(self, args: dict, before: Any, cart: dict) -> tuple[bool, Any]:
        if cart.get("total", 0) <= self.max_total:
            return True, cart
        # Roll back the change that pushed the cart over the user's ceiling.
        dish_id = args["dish_id"].upper()
        prev_items = before.get("items", []) if isinstance(before, dict) else []
        if prev_items and before.get("restaurant_id") != cart.get("restaurant_id"):
            await self._invoke("update_cart_item", {"dish_id": dish_id, "quantity": 0})
            for item in prev_items:
                await self._invoke(
                    "add_to_cart", {"dish_id": item["dish_id"], "quantity": item["quantity"], "replace_cart": True}
                )
        else:
            previous = next((i["quantity"] for i in prev_items if i["dish_id"] == dish_id and not i.get("added_by")), 0)
            await self._invoke("update_cart_item", {"dish_id": dish_id, "quantity": previous})
        return False, (
            f"BUDGET_LIMIT: that would make the cart ₹{cart['total']}, above the ₹{self.max_total} limit the user "
            "asked for. Choose a cheaper dish or a smaller quantity."
        )

    @property
    def cart_changed(self) -> bool:
        return any(c.ok and c.name in ("add_to_cart", "update_cart_item") for c in self.calls)
