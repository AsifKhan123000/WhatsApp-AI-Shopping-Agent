
import uuid
import json

from database import get_connection
from whatsapp_orders import (
    save_session,
    confirm_whatsapp_order
)

test_id = uuid.uuid4().hex
phone = "TEST_T20_" + test_id[:10]
sku = "TESTSKU_" + test_id[:10]
checkout_id = "TESTCHECKOUT_" + test_id
product_name = "Temporary T20 Product"

conn = get_connection()

try:
    cursor = conn.execute("""
        INSERT INTO products (sku, name, description, price, stock, category)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (
        sku,
        product_name,
        "Temporary regression test product",
        100.0,
        5,
        "Test"
    ))

    product_id = cursor.lastrowid
    conn.commit()

finally:
    conn.close()


try:
    checkout_data = {
        "cart": [
            {
                "sku": sku,
                "quantity": 2
            }
        ],
        "checkout": {
            "checkout_id": checkout_id,
            "customer_name": "T20 Test Customer",
            "delivery_address": "Temporary Test Address"
        }
    }

    save_session(phone, "awaiting_confirmation", checkout_data)

    print("\n========== FIRST CONFIRMATION ==========")
    first_response = confirm_whatsapp_order(phone)
    print(first_response)

    print("\n========== SECOND CONFIRMATION ==========")
    second_response = confirm_whatsapp_order(phone)
    print(second_response)

    conn = get_connection()

    try:
        orders = conn.execute("""
            SELECT order_number
            FROM orders
            WHERE checkout_id = ?
        """, (checkout_id,)).fetchall()

        product = conn.execute("""
            SELECT stock
            FROM products
            WHERE id = ?
        """, (product_id,)).fetchone()

        session = conn.execute("""
            SELECT state
            FROM whatsapp_sessions
            WHERE phone = ?
        """, (phone,)).fetchone()

        print("\n========== T20 VERIFICATION ==========")
        print("Orders created:", len(orders))
        print("Remaining stock:", product["stock"])
        print("Session:", "CLEARED" if session is None else session["state"])

        assert len(orders) == 1
        assert product["stock"] == 3
        assert session is None
        assert "successfully" in first_response.lower()

        print("\nT20 PASSED")

    finally:
        conn.close()

finally:
    conn = get_connection()

    try:
        conn.execute("DELETE FROM whatsapp_sessions WHERE phone = ?", (phone,))

        conn.execute("""
            DELETE FROM order_items
            WHERE order_id IN (
                SELECT id FROM orders WHERE checkout_id = ?
            )
        """, (checkout_id,))

        conn.execute("DELETE FROM orders WHERE checkout_id = ?", (checkout_id,))
        conn.execute("DELETE FROM customers WHERE phone = ?", (phone,))
        conn.execute("DELETE FROM products WHERE id = ?", (product_id,))

        conn.commit()

        print("\nT20 temporary records cleaned up.")

    finally:
        conn.close()
