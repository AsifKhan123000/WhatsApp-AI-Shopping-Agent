
import uuid

from database import get_connection
from orders import create_order, track_order

sku = "T24-" + uuid.uuid4().hex[:8].upper()
phone = "TEST_T24_" + uuid.uuid4().hex[:8]
checkout_id = str(uuid.uuid4())

product_id = None
order_number = None

try:
    conn = get_connection()

    try:
        cursor = conn.execute("""
            INSERT INTO products
                (sku, name, description, price, stock, category)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            sku,
            "T24 Test Product",
            "Temporary tracking test product",
            250,
            5,
            "Testing"
        ))

        product_id = cursor.lastrowid
        conn.commit()

    finally:
        conn.close()

    order_number = create_order(
        customer_name="T24 Test Customer",
        phone=phone,
        items=[{"sku": sku, "quantity": 2}],
        delivery_address="TEST ADDRESS",
        checkout_id=checkout_id
    )

    print("\n--- Valid order tracking ---")

    result = track_order(order_number)

    assert result is not None
    assert result["order_number"] == order_number
    assert result["status"] == "Pending"
    assert result["total_amount"] == 500

    print("\nValid order tracking: PASSED")

    print("\n--- Invalid order tracking ---")

    invalid_result = track_order(
        "ORD-INVALID-T24-000"
    )

    assert invalid_result is None

    print("Invalid order handling: PASSED")

    print("\nT24 PASSED")

finally:
    conn = get_connection()

    try:
        if order_number:
            order = conn.execute(
                "SELECT id FROM orders WHERE order_number = ?",
                (order_number,)
            ).fetchone()

            if order:
                conn.execute(
                    "DELETE FROM order_items WHERE order_id = ?",
                    (order["id"],)
                )
                conn.execute(
                    "DELETE FROM orders WHERE id = ?",
                    (order["id"],)
                )

        conn.execute(
            "DELETE FROM customers WHERE phone = ?",
            (phone,)
        )

        if product_id:
            conn.execute(
                "DELETE FROM products WHERE id = ?",
                (product_id,)
            )

        conn.commit()

    finally:
        conn.close()
