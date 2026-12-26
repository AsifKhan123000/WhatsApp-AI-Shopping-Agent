import json
import uuid

from database import get_connection
from whatsapp_orders import recover_interrupted_checkouts

test_phone = "TEST_RECOVERY_" + uuid.uuid4().hex[:8]
test_checkout_id = str(uuid.uuid4())

conn = get_connection()

try:
    test_data = {
        "cart": [
            {
                "product_id": 1,
                "quantity": 1
            }
        ],
        "checkout": {
            "checkout_id": test_checkout_id,
            "customer_name": "Test Customer",
            "delivery_address": "Test Address"
        }
    }

    conn.execute("""
        INSERT INTO whatsapp_sessions (
            phone, state, session_data
        )
        VALUES (?, ?, ?)
    """, (
        test_phone,
        "processing",
        json.dumps(test_data)
    ))

    conn.commit()

finally:
    conn.close()


try:
    result = recover_interrupted_checkouts()

    conn = get_connection()

    try:
        session = conn.execute("""
            SELECT state
            FROM whatsapp_sessions
            WHERE phone = ?
        """, (test_phone,)).fetchone()

        print("\n========== T17 RESULT ==========")
        print("Recovery result:", result)
        print(
            "Session state:",
            session["state"] if session else "NOT FOUND"
        )

        assert session is not None
        assert session["state"] == "awaiting_confirmation"
        assert result["retryable"] >= 1

        print("T17 PASSED")

    finally:
        conn.close()

finally:
    conn = get_connection()
    try:
        conn.execute(
            "DELETE FROM whatsapp_sessions WHERE phone = ?",
            (test_phone,)
        )
        conn.commit()
    finally:
        conn.close()