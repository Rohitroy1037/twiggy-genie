
import os

from mcp.server.fastmcp import FastMCP, Context

from app.database.mongodb import (
    connect_to_database,
    close_database
)

from app.utils.mcp_auth import get_mcp_user

from app.services.restaurant_service import (
    search_restaurants as search_restaurants_service,
    add_delivery_estimates
)

from app.services.menu_service import get_restaurant_menu

from app.services.cart_service import (
    add_item_to_cart,
    get_user_cart,
    remove_cart_item
)

from app.services.order_service import (
    preview_order as preview_order_service,
    place_order as place_order_service,
    track_order as track_order_service,
    cancel_order as cancel_order_service,
    confirm_high_value_order as confirm_high_value_order_service
)


mcp = FastMCP(
    name="Twiggy Genie",
    host=os.getenv("MCP_HOST", "127.0.0.1"),
    port=int(os.getenv("PORT") or os.getenv("MCP_PORT", "8001")),
    streamable_http_path="/mcp",
    json_response=True
)


@mcp.tool()
def search_restaurants(
    ctx: Context,
    city: str | None = None,
    cuisine: str | None = None,
    min_rating: float | None = None,
    is_open: bool | None = None,
    veg_only: bool | None = None,
    max_price: float | None = None
) -> dict:
    """Search restaurants by city, cuisine, rating, availability, and
    whether they have vegetarian dishes or dishes up to max_price."""

    user = get_mcp_user(ctx)

    search_city = city if city else user.get("city")

    restaurants = search_restaurants_service(
        city=search_city,
        cuisine=cuisine,
        min_rating=min_rating,
        is_open=is_open,
        veg_only=veg_only,
        max_price=max_price
    )

    restaurants = add_delivery_estimates(restaurants, user)

    return {
        "message": "Restaurants fetched successfully",
        "total_restaurants": len(restaurants),
        "filters": {
            "city": search_city,
            "cuisine": cuisine,
            "min_rating": min_rating,
            "is_open": is_open,
            "veg_only": veg_only,
            "max_price": max_price
        },
        "restaurants": restaurants
    }


@mcp.tool()
def get_menu(
    ctx: Context,
    restaurant_id: str,
    veg_type: str | None = None,
    jain_friendly: bool | None = None,
    max_price: float | None = None
) -> dict:
    """Get restaurant menu with dietary and allergen filtering."""

    user = get_mcp_user(ctx)

    menu = get_restaurant_menu(
        restaurant_id=restaurant_id,
        user_profile=user,
        veg_type=veg_type,
        jain_friendly=jain_friendly,
        max_price=max_price
    )

    if menu is None:
        return {
            "message": "Restaurant not found",
            "restaurant_id": restaurant_id
        }

    return {
        "message": "Restaurant menu fetched successfully",
        "restaurant": menu["restaurant"],
        "total_dishes": menu["total_dishes"],
        "dishes": menu["dishes"]
    }



@mcp.tool()
def add_to_cart(
    ctx: Context,
    dish_id: str,
    quantity: int = 1
) -> dict:
    """
    Add or remove a dish from the authenticated user's cart.

    quantity > 0: Add the specified quantity.
    quantity = 0: Remove the dish completely.
    quantity < 0: Invalid quantity.
    """

    user = get_mcp_user(ctx)

    if quantity < 0:
        return {
            "error": "Quantity cannot be negative."
        }

    if quantity == 0:
        cart = remove_cart_item(
            user=user,
            dish_id=dish_id
        )

        return {
            "message": "Item removed from cart successfully",
            "cart": cart
        }

    cart = add_item_to_cart(
        user=user,
        dish_id=dish_id,
        quantity=quantity
    )

    return {
        "message": "Item added to cart successfully",
        "cart": cart
    }



@mcp.tool()
def view_cart(ctx: Context) -> dict:
    """View the authenticated user's cart."""

    user = get_mcp_user(ctx)

    cart = get_user_cart(user)

    return {
        "message": "Cart fetched successfully",
        "cart": cart
    }


@mcp.tool()
def preview_order(
    ctx: Context,
    delivery_address: str
) -> dict:
    """Generate an order preview without placing the order."""

    user = get_mcp_user(ctx)

    preview = preview_order_service(
        user=user,
        delivery_address=delivery_address
    )

    return {
        "message": "Order preview generated successfully",
        "preview": preview
    }


@mcp.tool()
def confirm_high_value_order(
    ctx: Context,
    confirmation_id: str
) -> dict:
    """Record the authenticated user's separate second confirmation for an order above Rs. 2000."""
    user = get_mcp_user(ctx)
    return confirm_high_value_order_service(
        user=user,
        confirmation_id=confirmation_id
    )


@mcp.tool()
def place_order(
    ctx: Context,
    confirmation_id: str,
    high_value_confirmation_token: str | None = None
) -> dict:
    """Place an order using a valid preview confirmation ID."""

    user = get_mcp_user(ctx)

    order = place_order_service(
        user=user,
        confirmation_id=confirmation_id,
        high_value_confirmation_token=high_value_confirmation_token
    )

    return {
        "message": "Order placed successfully",
        "order": order
    }


@mcp.tool()
def track_order(
    ctx: Context,
    order_id: str
) -> dict:
    """Track the authenticated user's order."""

    user = get_mcp_user(ctx)

    return track_order_service(
        user=user,
        order_id=order_id
    )


@mcp.tool()
def cancel_order(
    ctx: Context,
    order_id: str,
    reason: str = "User requested cancellation"
) -> dict:
    """Cancel an eligible order belonging to the authenticated user."""

    user = get_mcp_user(ctx)

    return cancel_order_service(
        user=user,
        order_id=order_id,
        reason=reason
    )


if __name__ == "__main__":

    try:
        connect_to_database()
        print("MCP MongoDB connection established!")

        mcp.run(transport="streamable-http")

    finally:
        close_database()
        print("MCP MongoDB connection closed.")
