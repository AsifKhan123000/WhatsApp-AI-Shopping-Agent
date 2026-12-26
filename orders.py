
import sqlite3
import uuid

from database import get_connection


# 1. Register or retrieve a customer
def get_or_create_customer(name, phone, language="English"):

    if not name.strip() or not phone.strip():
        raise ValueError("Customer name and phone are required.")

    conn = get_connection()

    try:
        conn.execute("""
            INSERT INTO customers (name, phone, language)
            VALUES (?, ?, ?)
            ON CONFLICT(phone) DO UPDATE SET
                name = excluded.name,
                language = excluded.language
        """, (name.strip(), phone.strip(), language))

        customer = conn.execute("""
            SELECT * FROM customers WHERE phone = ?
        """, (phone.strip(),)).fetchone()

        return dict(customer)

    finally:
        conn.close()


# 2. Create a new order with duplicate checkout protection
def create_order(
    customer_name,
    phone,
    items,
    language="English",
    delivery_address=None,
    checkout_id=None
):

    if not items:
        raise ValueError("An order must contain at least one product.")

    if not customer_name.strip() or not phone.strip():
        raise ValueError("Customer name and phone are required.")

    conn = get_connection()

    try:
        # Start an atomic database transaction
        conn.execute("BEGIN IMMEDIATE")

        # Check whether this checkout has already created an order
        if checkout_id:

            existing_order = conn.execute("""
                SELECT order_number
                FROM orders
                WHERE checkout_id = ?
            """, (checkout_id,)).fetchone()

            if existing_order:

                order_number = existing_order["order_number"]

                conn.commit()

                print(
                    "This checkout already created an order:",
                    order_number
                )

                return order_number

        # Register customer
        conn.execute("""
            INSERT INTO customers (name, phone, language)
            VALUES (?, ?, ?)
            ON CONFLICT(phone) DO UPDATE SET
                name = excluded.name,
                language = excluded.language
        """, (customer_name.strip(), phone.strip(), language))

        customer = conn.execute("""
            SELECT id FROM customers WHERE phone = ?
        """, (phone.strip(),)).fetchone()

        customer_id = customer["id"]

        # Validate products and calculate total
        order_products = []
        total_amount = 0

        for item in items:

            sku = item["sku"]
            quantity = item["quantity"]

            if (
                not isinstance(quantity, int)
                or isinstance(quantity, bool)
                or quantity <= 0
            ):
                raise ValueError(
                    "Quantity must be a positive integer."
                )

            product = conn.execute("""
                SELECT * FROM products WHERE sku = ?
            """, (sku,)).fetchone()

            if product is None:
                raise ValueError(
                    f"Product {sku} does not exist."
                )

            if product["stock"] < quantity:
                raise ValueError(
                    f"Insufficient stock for {product['name']}."
                )

            price = product["price"]
            subtotal = price * quantity

            total_amount += subtotal

            order_products.append({
                "product_id": product["id"],
                "sku": sku,
                "quantity": quantity,
                "price": price
            })

        # Generate unique order number
        order_number = "ORD-" + uuid.uuid4().hex[:8].upper()

        # Insert order, including checkout ID
        cursor = conn.execute("""
            INSERT INTO orders
            (
                order_number,
                customer_id,
                total_amount,
                status,
                delivery_address,
                checkout_id
            )
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            order_number,
            customer_id,
            total_amount,
            "Pending",
            delivery_address.strip() if delivery_address else None,
            checkout_id
        ))

        order_id = cursor.lastrowid

        # Insert order items and update stock
        for item in order_products:

            conn.execute("""
                INSERT INTO order_items
                (order_id, product_id, quantity, unit_price)
                VALUES (?, ?, ?, ?)
            """, (
                order_id,
                item["product_id"],
                item["quantity"],
                item["price"]
            ))

            conn.execute("""
                UPDATE products
                SET stock = stock - ?
                WHERE id = ?
            """, (
                item["quantity"],
                item["product_id"]
            ))

        conn.commit()

        print("\nORDER CREATED SUCCESSFULLY!")
        print("Order ID:", order_number)
        print("Customer:", customer_name)
        print(f"Total: Rs. {total_amount:.2f}")

        return order_number

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()


# 3. Track an order
def track_order(order_number):

    conn = get_connection()

    try:
        order = conn.execute("""
            SELECT
                orders.order_number,
                customers.name,
                customers.phone,
                orders.delivery_address,
                orders.total_amount,
                orders.status,
                orders.created_at
            FROM orders
            JOIN customers
                ON orders.customer_id = customers.id
            WHERE orders.order_number = ?
        """, (order_number,)).fetchone()

        if order is None:
            print("Order not found.")
            return None

        print("\n========== ORDER DETAILS ==========")
        print("Order ID:", order["order_number"])
        print("Customer:", order["name"])
        print("Phone:", order["phone"])
        print(
            "Delivery address:",
            order["delivery_address"] or "Not provided"
        )
        print(f"Total: Rs. {order['total_amount']:.2f}")
        print("Status:", order["status"])
        print("Date:", order["created_at"])

        items = conn.execute("""
            SELECT
                products.name,
                order_items.quantity,
                order_items.unit_price
            FROM order_items
            JOIN products
                ON order_items.product_id = products.id
            WHERE order_items.order_id = (
                SELECT id FROM orders
                WHERE order_number = ?
            )
        """, (order_number,)).fetchall()

        print("\nORDERED PRODUCTS:")

        for item in items:
            print(
                f"{item['name']} x {item['quantity']} "
                f"= Rs. {item['unit_price'] * item['quantity']:.2f}"
            )

        return dict(order)

    finally:
        conn.close()


# 4. Update order status

# 4. Update order status
def update_order_status(order_number, new_status):

    allowed_statuses = [
        "Pending",
        "Confirmed",
        "Processing",
        "Shipped",
        "Delivered",
        "Cancelled"
    ]

    if new_status not in allowed_statuses:
        raise ValueError("Invalid order status.")

    conn = get_connection()

    try:
        conn.execute("BEGIN IMMEDIATE")

        order = conn.execute("""
            SELECT id, status, delivered_at
            FROM orders
            WHERE order_number = ?
        """, (order_number,)).fetchone()

        if order is None:
            conn.rollback()
            return False

        old_status = order["status"]

        if old_status == "Cancelled":
            raise ValueError(
                "A cancelled order cannot be changed again."
            )

        # Delivered orders cannot be cancelled or reopened.
        if old_status == "Delivered" and new_status != "Delivered":
            raise ValueError(
                "This order has already been delivered. "
                "Use the return request process instead."
            )

        # Cancellation is allowed only before shipping.
        if new_status == "Cancelled" and old_status == "Shipped":
            raise ValueError(
                "This order has already been shipped. "
                "Cancellation is not allowed."
            )

        # Restore inventory only for eligible cancellations.
        if new_status == "Cancelled":

            items = conn.execute("""
                SELECT product_id, quantity
                FROM order_items
                WHERE order_id = ?
            """, (order["id"],)).fetchall()

            for item in items:
                conn.execute("""
                    UPDATE products
                    SET stock = stock + ?
                    WHERE id = ?
                """, (
                    item["quantity"],
                    item["product_id"]
                ))

        # Record delivery time when an order becomes Delivered.
        if new_status == "Delivered":
            conn.execute("""
                UPDATE orders
                SET status = 'Delivered',
                    delivered_at = COALESCE(
                        delivered_at,
                        CURRENT_TIMESTAMP
                    )
                WHERE id = ?
            """, (order["id"],))

        else:
            conn.execute("""
                UPDATE orders
                SET status = ?
                WHERE id = ?
            """, (new_status, order["id"]))

        conn.commit()

        print("Order status updated to:", new_status)

        if new_status == "Delivered":
            print("Delivery timestamp recorded.")

        if new_status == "Cancelled":
            print("Inventory has been restored.")

        return True

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()


# 5. Display all orders
def get_all_orders():

    conn = get_connection()

    try:
        orders = conn.execute("""
            SELECT
                orders.order_number,
                customers.name,
                orders.total_amount,
                orders.status,
                orders.created_at
            FROM orders
            JOIN customers
                ON orders.customer_id = customers.id
            ORDER BY orders.id DESC
        """).fetchall()

        return orders

    finally:
        conn.close()


def get_order_details(order_number):

    conn = get_connection()

    try:
        order = conn.execute("""
            SELECT
                orders.order_number,
                customers.name,
                customers.phone,
                orders.delivery_address,
                orders.total_amount,
                orders.status,
                orders.created_at
            FROM orders
            JOIN customers
                ON orders.customer_id = customers.id
            WHERE orders.order_number = ?
        """, (order_number,)).fetchone()

        if order is None:
            return None

        items = conn.execute("""
            SELECT
                products.name,
                products.sku,
                order_items.quantity,
                order_items.unit_price
            FROM order_items
            JOIN products
                ON order_items.product_id = products.id
            WHERE order_items.order_id = (
                SELECT id FROM orders
                WHERE order_number = ?
            )
        """, (order_number,)).fetchall()

        return {
            "order": dict(order),
            "items": [dict(item) for item in items]
        }

    finally:
        conn.close()

def cancel_customer_order(order_number, customer_phone):
    """
    Cancel an order only if it belongs to the requesting customer.
    """

    details = get_order_details(order_number)

    if not details:
        return {
            "success": False,
            "message": "Order not found. Please check your order number."
        }

    order = details["order"]

    # Verify customer ownership
    if order["phone"] != customer_phone:
        return {
            "success": False,
            "message": "You are not authorized to cancel this order."
        }

    if order["status"] == "Shipped":
        return {
            "success": False,
            "message": "Your order has already been shipped and cannot be cancelled."
        }

    if order["status"] == "Delivered":
        return {
            "success": False,
            "message": "Your order has already been delivered. You can submit a return request instead."
        }

    if order["status"] == "Cancelled":
        return {
            "success": False,
            "message": "This order has already been cancelled."
        }

    try:
        success = update_order_status(order_number, "Cancelled")

        if success:
            return {
                "success": True,
                "message": (
                    f"Your order {order_number} has been cancelled successfully."
                )
            }

        return {
            "success": False,
            "message": "Unable to cancel this order."
        }

    except ValueError as error:
        return {
            "success": False,
            "message": str(error)
        }

# 6. Display order catalog
def display_all_orders():

    orders = get_all_orders()

    print("\n========== ALL ORDERS ==========")

    if not orders:
        print("No orders available.")
        return

    for order in orders:
        print(
            f"\nOrder: {order['order_number']}\n"
            f"Customer: {order['name']}\n"
            f"Total: Rs. {order['total_amount']:.2f}\n"
            f"Status: {order['status']}\n"
        )

    print("Total orders:", len(orders))



# ============================================================
# 7. RETURN AND REFUND MANAGEMENT
# ============================================================

def get_return_eligibility(order_number, phone):
    """Check whether a customer can request a return within 3 days."""

    conn = get_connection()

    try:
        order = conn.execute("""
            SELECT
                orders.id,
                orders.order_number,
                orders.status,
                orders.delivered_at,
                customers.phone
            FROM orders
            JOIN customers
                ON orders.customer_id = customers.id
            WHERE orders.order_number = ?
              AND customers.phone = ?
        """, (order_number, phone)).fetchone()

        if order is None:
            return {
                "eligible": False,
                "message": "Order not found for this customer."
            }

        if order["status"] != "Delivered":
            return {
                "eligible": False,
                "message": "Only delivered orders can be returned."
            }

        if not order["delivered_at"]:
            return {
                "eligible": False,
                "message": "Delivery date is not available. Please contact support."
            }

        eligibility = conn.execute("""
            SELECT
                datetime('now') <= datetime(
                    ?, '+3 days'
                ) AS is_eligible,
                datetime(?, '+3 days') AS deadline
        """, (
            order["delivered_at"],
            order["delivered_at"]
        )).fetchone()

        if not eligibility["is_eligible"]:
            return {
                "eligible": False,
                "message": "The 3-day return window has expired.",
                "delivered_at": order["delivered_at"],
                "deadline": eligibility["deadline"]
            }

        return {
            "eligible": True,
            "message": "This order is eligible for a return request.",
            "delivered_at": order["delivered_at"],
            "deadline": eligibility["deadline"]
        }

    finally:
        conn.close()


def create_return_request(order_number, phone, reason):
    """Create a return request for an eligible delivered order."""

    if not order_number.strip():
        raise ValueError("Order number is required.")

    if not phone.strip():
        raise ValueError("Customer phone is required.")

    if not reason.strip():
        raise ValueError("Please provide a return reason.")

    conn = get_connection()

    try:
        conn.execute("BEGIN IMMEDIATE")

        order = conn.execute("""
            SELECT
                orders.id,
                orders.status,
                orders.delivered_at
            FROM orders
            JOIN customers
                ON orders.customer_id = customers.id
            WHERE orders.order_number = ?
              AND customers.phone = ?
        """, (
            order_number.strip(),
            phone.strip()
        )).fetchone()

        if order is None:
            raise ValueError(
                "Order not found for this customer."
            )

        if order["status"] != "Delivered":
            raise ValueError(
                "Only delivered orders can be returned."
            )

        if not order["delivered_at"]:
            raise ValueError(
                "Delivery date is unavailable."
            )

        eligibility = conn.execute("""
            SELECT datetime('now') <= datetime(
                ?, '+3 days'
            ) AS is_eligible
        """, (order["delivered_at"],)).fetchone()

        if not eligibility["is_eligible"]:
            raise ValueError(
                "The 3-day return window has expired."
            )

        existing_request = conn.execute("""
            SELECT id, status
            FROM return_requests
            WHERE order_id = ?
        """, (order["id"],)).fetchone()

        if existing_request:
            raise ValueError(
                "A return request already exists for this order. "
                f"Request status: {existing_request['status']}."
            )

        cursor = conn.execute("""
            INSERT INTO return_requests (
                order_id,
                reason,
                status
            )
            VALUES (?, ?, 'Pending')
        """, (
            order["id"],
            reason.strip()
        ))

        request_id = cursor.lastrowid

        conn.commit()

        return {
            "success": True,
            "request_id": request_id,
            "message": (
                "Your return request has been submitted "
                "and is awaiting admin review."
            )
        }

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()


def get_all_return_requests():
    """Retrieve all return requests for the admin dashboard."""

    conn = get_connection()

    try:
        requests = conn.execute("""
            SELECT
                return_requests.id,
                orders.order_number,
                customers.name,
                customers.phone,
                orders.total_amount,
                return_requests.reason,
                return_requests.status,
                return_requests.requested_at,
                return_requests.reviewed_at,
                return_requests.admin_note
            FROM return_requests
            JOIN orders
                ON return_requests.order_id = orders.id
            JOIN customers
                ON orders.customer_id = customers.id
            ORDER BY return_requests.id DESC
        """).fetchall()

        return [dict(request) for request in requests]

    finally:
        conn.close()


def review_return_request(request_id, decision, admin_note=None):
    """Approve or reject a pending return request."""

    allowed_decisions = ["Approved", "Rejected"]

    if decision not in allowed_decisions:
        raise ValueError(
            "Decision must be Approved or Rejected."
        )

    conn = get_connection()

    try:
        conn.execute("BEGIN IMMEDIATE")

        request = conn.execute("""
            SELECT
                return_requests.id,
                return_requests.status,
                orders.status AS order_status
            FROM return_requests
            JOIN orders
                ON return_requests.order_id = orders.id
            WHERE return_requests.id = ?
        """, (request_id,)).fetchone()

        if request is None:
            raise ValueError("Return request not found.")

        if request["status"] != "Pending":
            raise ValueError(
                "This return request has already been reviewed."
            )

        if request["order_status"] != "Delivered":
            raise ValueError(
                "The associated order is no longer eligible for return review."
            )

        conn.execute("""
            UPDATE return_requests
            SET
                status = ?,
                reviewed_at = CURRENT_TIMESTAMP,
                admin_note = ?
            WHERE id = ?
        """, (
            decision,
            admin_note.strip() if admin_note else None,
            request_id
        ))

        conn.commit()

        return True

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()


# Testing the order management module
if __name__ == "__main__":

    print("\nORDER MANAGEMENT SYSTEM")

    demo_order = create_order(
        customer_name="Asif",
        phone="+923001234567",
        language="English",
        items=[
            {"sku": "SKU001", "quantity": 2},
            {"sku": "SKU002", "quantity": 1}
        ]
    )

    if demo_order:
        track_order(demo_order)

        update_order_status(
            demo_order,
            "Confirmed"
        )

        track_order(demo_order)

    display_all_orders()
