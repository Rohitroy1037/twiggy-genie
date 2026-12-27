import asyncio
import json
import os
from uuid import uuid4

import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client


API_BASE_URL = os.getenv("API_BASE_URL", "").rstrip("/")
MCP_URL = os.getenv("MCP_URL", "")
DELIVERY_ADDRESS = "Connaught Place, New Delhi, Delhi, India"


def tool_text(result):
    return "\n".join(
        item.text for item in result.content
        if hasattr(item, "text") and item.text
    )


async def call_tool(session, name, arguments, allow_error=False):
    result = await session.call_tool(name, arguments)
    content = tool_text(result)

    if result.isError:
        if allow_error:
            return None, content
        raise RuntimeError(f"MCP tool {name} failed: {content}")

    try:
        return json.loads(content), content
    except json.JSONDecodeError as error:
        raise RuntimeError(
            f"MCP tool {name} returned non-JSON content: {content}"
        ) from error


async def create_test_token(client, budget):
    origin = "https://twiggy-genie-rohitroy1037s-projects.vercel.app"
    preflight = await client.options(
        f"{API_BASE_URL}/api/auth/signup",
        headers={
            "Origin": origin,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "authorization,content-type"
        }
    )
    preflight.raise_for_status()
    if preflight.headers.get("access-control-allow-origin") != origin:
        raise RuntimeError(
            "Production API CORS does not allow the deployed Vercel origin."
        )

    email = f"twiggy-smoke-{uuid4().hex}@example.com"
    password = f"Smoke-{uuid4().hex}!"
    profile = {
        "diet": "veg",
        "allergens": [],
        "city": "Delhi",
        "budget": budget
    }

    signup = await client.post(
        f"{API_BASE_URL}/api/auth/signup",
        json={"email": email, "password": password, **profile}
    )
    signup.raise_for_status()
    if signup.status_code != 201:
        raise RuntimeError(f"Unexpected signup status: {signup.status_code}")

    login = await client.post(
        f"{API_BASE_URL}/api/auth/login",
        json={"email": email, "password": password}
    )
    login.raise_for_status()
    token = login.json().get("access_token")
    if not token:
        raise RuntimeError("Login did not return an access token.")

    return token, {
        "signup": "passed",
        "login": "passed",
        "cors_preflight": "passed"
    }


async def find_test_dish(session):
    search, _ = await call_tool(
        session,
        "search_restaurants",
        {
            "city": "Delhi",
            "is_open": True,
            "veg_only": True
        }
    )

    restaurants = search.get("restaurants", [])
    if not restaurants:
        raise RuntimeError("No open vegetarian restaurants were returned.")

    # Prefer a known open Delhi restaurant with a higher-priced vegetarian
    # dish so the high-value confirmation branch can be exercised.
    restaurants = sorted(
        restaurants,
        key=lambda restaurant: restaurant.get("id") != "R009"
    )

    best = None
    for restaurant in restaurants:
        menu, _ = await call_tool(
            session,
            "get_menu",
            {
                "restaurant_id": restaurant["id"],
                "veg_type": "veg"
            }
        )
        dishes = menu.get("dishes", [])
        if not dishes:
            continue

        dish = max(dishes, key=lambda item: float(item.get("price", 0)))
        candidate = (float(dish.get("price", 0)), restaurant, dish)
        if best is None or candidate[0] > best[0]:
            best = candidate

        if candidate[0] >= 350:
            break

    if best is None or best[0] <= 0:
        raise RuntimeError("No verified vegetarian dish with a valid price was found.")

    return best[1], best[2]


def extract_order_id(payload):
    order = payload.get("order", payload)
    if isinstance(order, dict) and isinstance(order.get("order"), dict):
        order = order["order"]
    if not isinstance(order, dict) or not order.get("order_id"):
        raise RuntimeError(f"Order ID missing from response: {payload}")
    return order["order_id"]


async def run_order_flow(client, high_value):
    budget = 5000
    token, auth = await create_test_token(client, budget)
    headers = {"Authorization": f"Bearer {token}"}

    async with streamablehttp_client(
        MCP_URL,
        headers=headers,
        timeout=30,
        terminate_on_close=True
    ) as (read, write, _):
        async with ClientSession(read, write) as session:
            await session.initialize()

            restaurant, dish = await find_test_dish(session)
            price = float(dish["price"])

            quantity = int(2000 // price) + 1 if high_value else 1
            if quantity > 20:
                raise RuntimeError(
                    "Selected dish price is too low to test the high-value "
                    "threshold within the per-dish quantity limit."
                )

            await call_tool(
                session,
                "add_to_cart",
                {"dish_id": dish["id"], "quantity": quantity}
            )
            cart, _ = await call_tool(session, "view_cart", {})
            cart_data = cart.get("cart", cart)
            if not cart_data.get("items"):
                raise RuntimeError("Cart did not contain the added test dish.")

            preview_result, _ = await call_tool(
                session,
                "preview_order",
                {"delivery_address": DELIVERY_ADDRESS}
            )
            preview = preview_result.get("preview", preview_result)
            confirmation_id = preview.get("confirmation_id")
            if not confirmation_id:
                raise RuntimeError("Order preview did not return a confirmation ID.")

            total = float(preview.get("total_amount", 0))
            requires_second = total > 2000
            if requires_second != high_value:
                raise RuntimeError(
                    f"Unexpected preview total {total}; "
                    f"requires_additional_confirmation={requires_second}"
                )

            high_value_token = None
            if high_value:
                rejected = await session.call_tool(
                    "place_order",
                    {"confirmation_id": confirmation_id}
                )
                error_text = tool_text(rejected)
                if not rejected.isError or "second confirmation" not in error_text.lower():
                    raise RuntimeError(
                        "High-value order was not safely blocked without "
                        f"the second confirmation: {error_text}"
                    )

                confirmation_response = await client.post(
                    f"{API_BASE_URL}/api/orders/confirm-high-value",
                    headers=headers,
                    json={"confirmation_id": confirmation_id}
                )
                confirmation_response.raise_for_status()
                high_value_token = confirmation_response.json().get(
                    "high_value_confirmation_token"
                )
                if not high_value_token:
                    raise RuntimeError("Second confirmation token was not issued.")

            placed, _ = await call_tool(
                session,
                "place_order",
                {
                    "confirmation_id": confirmation_id,
                    "high_value_confirmation_token": high_value_token
                }
            )
            order_id = extract_order_id(placed)

            tracked, _ = await call_tool(
                session,
                "track_order",
                {"order_id": order_id}
            )
            tracked_order = tracked.get("order", tracked)
            if not isinstance(tracked_order, dict):
                raise RuntimeError("Track order did not return order details.")

            cancelled, _ = await call_tool(
                session,
                "cancel_order",
                {
                    "order_id": order_id,
                    "reason": "Automated production smoke test cleanup"
                }
            )
            if cancelled.get("status") != "CANCELLED":
                raise RuntimeError(f"Test order was not cancelled: {cancelled}")

            final_cart, _ = await call_tool(session, "view_cart", {})
            final_cart_data = final_cart.get("cart", final_cart)
            if final_cart_data.get("items"):
                raise RuntimeError("Cart was not cleared after order placement.")

            return {
                "auth": auth,
                "order_id": order_id,
                "restaurant_id": restaurant["id"],
                "dish_id": dish["id"],
                "quantity": quantity,
                "total_amount": total,
                "second_confirmation_required": requires_second,
                "tracked": True,
                "cancelled": True,
                "cart_cleared": True
            }


async def main():
    if not API_BASE_URL or not MCP_URL:
        raise RuntimeError("API_BASE_URL and MCP_URL must be configured.")

    async with httpx.AsyncClient(timeout=40) as client:
        standard = await run_order_flow(client, high_value=False)
        high_value = await run_order_flow(client, high_value=True)

    print(json.dumps({
        "status": "passed",
        "standard_order": standard,
        "high_value_order": high_value,
        "mcp_tools_exercised": [
            "search_restaurants",
            "get_menu",
            "add_to_cart",
            "view_cart",
            "preview_order",
            "place_order",
            "track_order",
            "cancel_order"
        ]
    }, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
