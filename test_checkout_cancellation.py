
import json
import uuid

from database import get_connection
from whatsapp_orders import (
    get_session,
    save_session,
    cancel_whatsapp_checkout
)

phone = "TEST_T23_" + uuid.uuid4().hex[:8]

cart = [
    {"sku": "TEST_SKU_001", "quantity": 2},
    {"sku": "TEST_SKU_002", "quantity": 1}
]

checkout_id = str(uuid.uuid4())

try:
    # Create a temporary checkout session.
    save_session(
        phone,
        "awaiting_confirmation",
        {
            "cart": cart,
            "customer_name": "T23 Test Customer",
            "delivery_address": "TEST ADDRESS",
            "checkout": {
                "checkout_id": checkout_id
            }
        }
    )

    print("Initial state:", get_session(phone)["state"])

    result = cancel_whatsapp_checkout(phone)

    print("\nCancellation response:")
    print(result)

    session = get_session(phone)

    print("\nFinal state:", session["state"])
    print("Cart preserved:", session["data"]["cart"] == cart)
    print("Checkout removed:", "checkout" not in session["data"])

    assert session["state"] == "shopping"
    assert session["data"]["cart"] == cart
    assert "checkout" not in session["data"]

    print("\nT23 PASSED")

finally:
    conn = get_connection()
    try:
        conn.execute(
            "DELETE FROM whatsapp_sessions WHERE phone = ?",
            (phone,)
        )
        conn.commit()
    finally:
        conn.close()
