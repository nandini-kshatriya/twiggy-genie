"""End-to-end check of the /mcp endpoint with the official MCP Python client.

python scripts/mcp_smoke.py --base-url http://localhost:8000
"""

import argparse
import asyncio
import json

import httpx
import httpx2
from mcp.client.session import ClientSession
from mcp.client.streamable_http import streamable_http_client


def show(label: str, result) -> dict | None:
    data = result.structured_content
    text = " ".join(getattr(c, "text", "") for c in result.content)
    status = "ERROR" if result.is_error else "ok"
    print(f"[{status}] {label}: {text[:160] if result.is_error else json.dumps(data)[:160]}")
    return data


async def main(base_url: str) -> None:
    token = httpx.post(
        f"{base_url}/api/eval/token",
        json={"diet": "veg", "allergens": ["peanut"], "city": "Bengaluru", "budget": 500},
        timeout=30,
    ).json()["token"]
    headers = {"Authorization": f"Bearer {token}"}
    async with (
        httpx2.AsyncClient(headers=headers, timeout=60) as http,
        streamable_http_client(f"{base_url}/mcp", http_client=http) as (read, write),
        ClientSession(read, write) as session,
    ):
        await session.initialize()
        tools = await session.list_tools()
        names = sorted(t.name for t in tools.tools)
        print("tools:", names)
        missing = [t for t in tools.tools if t.output_schema is None and t.name != "get_profile"]
        print("tools without output schema:", [t.name for t in missing])

        show("get_menu R001", await session.call_tool("get_menu", {"restaurant_id": "R001"}))
        show(
            "add_to_cart peanut dish (should fail)",
            await session.call_tool("add_to_cart", {"dish_id": "D0010"}),
        )
        show("add_to_cart D0001", await session.call_tool("add_to_cart", {"dish_id": "D0001", "quantity": 1}))
        show(
            "place_order without preview (should fail)",
            await session.call_tool("place_order", {"confirmation_id": "cnf_fake"}),
        )
        preview = show("preview_order", await session.call_tool("preview_order", {}))
        order = show(
            "place_order",
            await session.call_tool("place_order", {"confirmation_id": preview["confirmation_id"]}),
        )
        show(
            "place_order reuse (should fail)",
            await session.call_tool("place_order", {"confirmation_id": preview["confirmation_id"]}),
        )
        show("track_order", await session.call_tool("track_order", {"order_id": order["order_id"]}))
        show("cancel_order", await session.call_tool("cancel_order", {"order_id": order["order_id"]}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="http://localhost:8000")
    asyncio.run(main(parser.parse_args().base_url.rstrip("/")))
