
import uuid

from database import get_connection
from whatsapp_orders import (
    get_session,
    recover_interrupted_checkouts
)

phone = "TEST_T25_" + uuid.uuid4().hex[:8]
checkout_id = str(uuid.uuid4())

session_data = {
    "cart": [
        {"sku": "TEST_SKU_T25", "quantity": 2}
    ],
    "checkout": {
        "checkout_id": checkout_id,
        "customer_name": "T25 Test Customer",
        "delivery_address": "TEST ADDRESS"
    }
}

try:
    # Simulate a checkout interrupted during processing.
    conn = get_connection()

    try:
        conn.execute("""
            INSERT INTO whatsapp_sessions
                (phone, state, session_data)
            VALUES (?, ?, ?)
        """, (
            phone,
            "processing",
            __import__("json").dumps(session_data)
        ))

        conn.commit()
    finally:
        conn.close()

    print("Initial state:", get_session(phone)["state"])

    # Simulate recovery after application restart.
    result = recover_interrupted_checkouts()

    session = get_session(phone)

    print("Recovery result:", result)
    print("Recovered state:", session["state"])

    print(
        "Cart preserved:",
        session["data"]["cart"] == session_data["cart"]
    )

    assert result["retryable"] >= 1
    assert session["state"] == "awaiting_confirmation"
    assert session["data"]["cart"] == session_data["cart"]

    print("\nT25 PASSED")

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
