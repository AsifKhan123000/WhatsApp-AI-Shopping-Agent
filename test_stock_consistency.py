
import uuid

from database import get_connection
from orders import create_order, update_order_status

sku = "T22-" + uuid.uuid4().hex[:8].upper()
phone = "TEST_T22_" + uuid.uuid4().hex[:8]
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
            "T22 Test Product",
            "Temporary regression test product",
            100,
            5,
            "Testing"
        ))

        product_id = cursor.lastrowid
        conn.commit()

    finally:
        conn.close()

    print("Initial stock: 5")

    order_number = create_order(
        customer_name="T22 Test Customer",
        phone=phone,
        items=[{"sku": sku, "quantity": 2}],
        delivery_address="TEST ADDRESS",
        checkout_id=checkout_id
    )

    assert order_number, "Order creation failed"

    conn = get_connection()
    try:
        stock_after_order = conn.execute(
            "SELECT stock FROM products WHERE id = ?",
            (product_id,)
        ).fetchone()["stock"]
    finally:
        conn.close()

    print("Stock after order:", stock_after_order)
    assert stock_after_order == 3

    update_order_status(order_number, "Cancelled")

    conn = get_connection()
    try:
        stock_after_cancel = conn.execute(
            "SELECT stock FROM products WHERE id = ?",
            (product_id,)
        ).fetchone()["stock"]
    finally:
        conn.close()

    print("Stock after cancellation:", stock_after_cancel)
    assert stock_after_cancel == 5

    print("\nT22 PASSED")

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
