
import uuid
import re
from unittest.mock import patch

from database import get_connection
from webhook import process_customer_message
from orders import track_order

sku = "T26-" + uuid.uuid4().hex[:8].upper()
phone = "TEST_T26_" + uuid.uuid4().hex[:8]
checkout_id = None

product_id = None
order_number = None

try:
    # 1. Create temporary product
    conn = get_connection()

    try:
        cursor = conn.execute("""
            INSERT INTO products
                (sku, name, description, price, stock, category)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            sku,
            "T26 Test Product",
            "Temporary end-to-end test product",
            100,
            5,
            "Testing"
        ))

        product_id = cursor.lastrowid
        conn.commit()

    finally:
        conn.close()

    print("\n--- 1. Greeting ---")

    greeting = process_customer_message(phone, "hi")

    assert "Welcome" in greeting
    print("Greeting: PASSED")

    # 2. Add product using actual cart logic.
    print("\n--- 2. Add product to cart ---")

    recognition_result = {
        "intent": "place_order",
        "items": [
            {"sku": sku, "quantity": 2}
        ]
    }

    with patch(
        "whatsapp_orders.extract_order_items_locally",
        return_value=recognition_result
    ):

        cart_response = process_customer_message(
            phone,
            "I want 2 T26 Test Products"
        )

    assert "T26 Test Product" in cart_response
    print(cart_response)
    print("Product addition: PASSED")

    # 3. View cart
    print("\n--- 3. View cart ---")

    cart_response = process_customer_message(
        phone,
        "cart"
    )

    assert "T26 Test Product" in cart_response
    assert "200.00" in cart_response

    print(cart_response)
    print("Cart verification: PASSED")

    # 4. Start checkout
    print("\n--- 4. Start checkout ---")

    checkout_response = process_customer_message(
        phone,
        "checkout"
    )

    assert "full name" in checkout_response.lower()
    print(checkout_response)

    # 5. Provide customer name
    print("\n--- 5. Customer name ---")

    name_response = process_customer_message(
        phone,
        "T26 Test Customer"
    )

    assert "delivery address" in name_response.lower()
    print(name_response)

    # 6. Provide delivery address
    print("\n--- 6. Delivery address ---")

    address_response = process_customer_message(
        phone,
        "T26 TEST ADDRESS BLOCK 123"
    )

    assert "200.00" in address_response
    print(address_response)

    # Capture checkout ID before confirmation.
    from whatsapp_orders import get_session

    session = get_session(phone)
    checkout_id = session["data"]["checkout"]["checkout_id"]

    assert session["state"] == "awaiting_confirmation"

    # 7. Confirm order
    print("\n--- 7. Confirm order ---")

    confirmation = process_customer_message(
        phone,
        "YES"
    )

    print(confirmation)

    assert "placed successfully" in confirmation.lower()

    match = re.search(
        r"Order Number:\s*(ORD-[A-Z0-9]+)",
        confirmation
    )

    assert match, "Order number not found"

    order_number = match.group(1)

    print("Confirmation: PASSED")

    # 8. Verify database order
    print("\n--- 8. Database verification ---")

    conn = get_connection()

    try:
        order = conn.execute("""
            SELECT order_number, total_amount, status
            FROM orders
            WHERE checkout_id = ?
        """, (checkout_id,)).fetchone()

        assert order is not None
        assert order["order_number"] == order_number
        assert order["total_amount"] == 200
        assert order["status"] == "Pending"

        print("Order number:", order["order_number"])
        print("Total:", order["total_amount"])
        print("Status:", order["status"])

    finally:
        conn.close()

    print("Database verification: PASSED")

    # 9. Verify inventory
    print("\n--- 9. Inventory verification ---")

    conn = get_connection()

    try:
        stock = conn.execute(
            "SELECT stock FROM products WHERE id = ?",
            (product_id,)
        ).fetchone()["stock"]
    finally:
        conn.close()

    print("Initial stock: 5")
    print("Remaining stock:", stock)

    assert stock == 3

    print("Inventory verification: PASSED")

    # 10. Track the newly created order
    print("\n--- 10. Order tracking ---")

    tracking = process_customer_message(
        phone,
        "track " + order_number
    )

    print(tracking)

    assert order_number in tracking
    assert "Pending" in tracking

    print("Order tracking: PASSED")

    print("\n================================")
    print("T26 COMPLETE SHOPPING JOURNEY PASSED")
    print("================================")

finally:
    # Clean up temporary test records.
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
            "DELETE FROM whatsapp_sessions WHERE phone = ?",
            (phone,)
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

    print("\nT26 test cleanup completed.")
