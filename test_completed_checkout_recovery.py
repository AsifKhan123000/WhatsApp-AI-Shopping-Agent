import json
import uuid

from database import get_connection
from whatsapp_orders import recover_interrupted_checkouts

test_id = uuid.uuid4().hex
test_phone = "TEST_T18_" + test_id[:8]
checkout_id = "CHECKOUT_T18_" + test_id
order_number = "TEST_ORDER_T18_" + test_id[:8]

conn = get_connection()

try:
    conn.execute("BEGIN")

    cursor = conn.execute("""
        INSERT INTO customers (name, phone, language)
        VALUES (?, ?, ?)
    """, ("Recovery Test Customer", test_phone, "English"))

    customer_id = cursor.lastrowid

    conn.execute("""
        INSERT INTO orders (
            order_number, customer_id, total_amount,
            status, delivery_address, checkout_id
        )
        VALUES (?, ?, ?, ?, ?, ?)
    """, (
        order_number,
        customer_id,
        0,
        "Pending",
        "Test Address",
        checkout_id
    ))

    test_data = {
        "cart": [{"product_id": 1, "quantity": 1}],
        "checkout": {
            "checkout_id": checkout_id,
            "customer_name": "Recovery Test Customer",
            "delivery_address": "Test Address"
        }
    }

    conn.execute("""
        INSERT INTO whatsapp_sessions (
            phone, state, session_data
        )
        VALUES (?, ?, ?)
    """, (test_phone, "processing", json.dumps(test_data)))

    conn.commit()

except Exception:
    conn.rollback()
    raise

finally:
    conn.close()


try:
    result = recover_interrupted_checkouts()

    conn = get_connection()

    try:
        session = conn.execute("""
            SELECT state FROM whatsapp_sessions WHERE phone = ?
        """, (test_phone,)).fetchone()

        order = conn.execute("""
            SELECT order_number, checkout_id
            FROM orders WHERE checkout_id = ?
        """, (checkout_id,)).fetchone()

        print("\n========== T18 RESULT ==========")
        print("Recovery result:", result)
        print("Session:", "DELETED" if session is None else session["state"])
        print("Existing order:", dict(order) if order else "NOT FOUND")

        assert session is None
        assert order is not None
        assert order["order_number"] == order_number
        assert result["recovered"] >= 1

        print("T18 PASSED")

    finally:
        conn.close()

finally:
    conn = get_connection()

    try:
        conn.execute("DELETE FROM whatsapp_sessions WHERE phone = ?", (test_phone,))
        conn.execute("DELETE FROM orders WHERE checkout_id = ?", (checkout_id,))
        conn.execute("DELETE FROM customers WHERE phone = ?", (test_phone,))
        conn.commit()
    finally:
        conn.close()