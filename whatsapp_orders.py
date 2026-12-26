
import json
import re
import uuid
from orders import create_order
from database import get_connection
from products import get_all_products
from gemini import extract_order_items


# ============================================================
# SESSION MANAGEMENT
# ============================================================

def get_session(phone):
    """Retrieve a customer's WhatsApp shopping session."""

    conn = get_connection()

    try:
        session = conn.execute("""
            SELECT phone, state, session_data
            FROM whatsapp_sessions
            WHERE phone = ?
        """, (phone,)).fetchone()

        if session is None:
            return {
                "phone": phone,
                "state": "idle",
                "data": {}
            }

        return {
            "phone": session["phone"],
            "state": session["state"],
            "data": json.loads(session["session_data"])
        }

    finally:
        conn.close()


def save_session(phone, state, data):
    """Save or update a customer's WhatsApp session."""

    conn = get_connection()

    try:
        conn.execute("""
            INSERT INTO whatsapp_sessions
            (phone, state, session_data, updated_at)
            VALUES (?, ?, ?, CURRENT_TIMESTAMP)
            ON CONFLICT(phone) DO UPDATE SET
                state = excluded.state,
                session_data = excluded.session_data,
                updated_at = CURRENT_TIMESTAMP
        """, (
            phone,
            state,
            json.dumps(data)
        ))

        conn.commit()

    finally:
        conn.close()


def clear_session(phone):
    """Reset a customer's WhatsApp shopping session."""

    conn = get_connection()

    try:
        conn.execute("""
            DELETE FROM whatsapp_sessions
            WHERE phone = ?
        """, (phone,))

        conn.commit()

    finally:
        conn.close()


# ============================================================
# LOCAL PRODUCT RECOGNITION (NO GEMINI REQUIRED)
# ============================================================

def normalize_text(text):
    """Normalize text for simple product matching."""

    text = text.lower()
    text = re.sub(r"[^a-z0-9\s]", " ", text)
    return " ".join(text.split())



def extract_order_items_locally(user_message, products):
    """
    Identify clear product purchase requests locally.
    Product questions are not treated as orders.
    """

    message = normalize_text(user_message)

    # Words and phrases that indicate a product question.
    question_phrases = [
        "what is",
        "what are",
        "price of",
        "how much",
        "do you have",
        "is there",
        "tell me about",
        "information about",
        "details about",
        "recommend",
        "suggest",
        "available",
        "in stock"
    ]

    if any(phrase in message for phrase in question_phrases):
        return {
            "intent": "unknown",
            "items": []
        }

    # Clear purchase indicators.
    order_phrases = [
        "add",
        "buy",
        "order",
        "purchase",
        "want",
        "need",
        "get",
        "put in cart"
    ]

    has_order_intent = any(
        phrase in message.split()
        or phrase in message
        for phrase in order_phrases
    )

    if not has_order_intent:
        return {
            "intent": "unknown",
            "items": []
        }

    quantity_words = {
        "one": 1,
        "two": 2,
        "three": 3,
        "four": 4,
        "five": 5,
        "six": 6,
        "seven": 7,
        "eight": 8,
        "nine": 9,
        "ten": 10
    }

    quantity_pattern = (
        r"(?:"
        r"(\d+)"
        r"|"
        r"(one|two|three|four|five|six|seven|eight|nine|ten)"
        r")"
    )

    found_items = []

    for product in products:

        product_name = normalize_text(product["name"])

        product_variants = {product_name}

        if product_name.endswith("s"):
            product_variants.add(product_name[:-1])
        else:
            product_variants.add(product_name + "s")

        matched_variant = None

        for variant in product_variants:

            pattern = (
                r"(?<![a-z0-9])"
                + re.escape(variant)
                + r"(?![a-z0-9])"
            )

            if re.search(pattern, message):
                matched_variant = variant
                break

        if not matched_variant:
            continue

        quantity = 1

        quantity_regex = (
            quantity_pattern
            + r"\s+(?:of\s+)?"
            + re.escape(matched_variant)
        )

        match = re.search(quantity_regex, message)

        if match:
            number = match.group(1)
            word = match.group(2)

            if number:
                quantity = int(number)
            elif word:
                quantity = quantity_words[word]

        if quantity <= 0 or quantity > 100:
            continue

        found_items.append({
            "sku": product["sku"],
            "quantity": quantity
        })

    if found_items:
        return {
            "intent": "place_order",
            "items": found_items
        }

    return {
        "intent": "unknown",
        "items": []
    }


# ============================================================
# ADD PRODUCTS TO CART
# ============================================================


def add_items_to_cart(phone, user_message):
    """Add products using local recognition before Gemini."""

    session = get_session(phone)

    try:
        products = get_all_products()

        # First attempt: local product recognition.
        result = extract_order_items_locally(
            user_message,
            products
        )

        # If local recognition found a product, validate it
        # BEFORE attempting Gemini.
        if result["intent"] == "place_order":

            current_cart = session["data"].get("cart", [])

            for new_item in result["items"]:

                product = next(
                    (
                        p for p in products
                        if p["sku"] == new_item["sku"]
                    ),
                    None
                )

                if product is None:
                    raise ValueError("Product not found.")

                existing_quantity = sum(
                    item["quantity"]
                    for item in current_cart
                    if item["sku"] == new_item["sku"]
                )

                requested_total = (
                    existing_quantity + new_item["quantity"]
                )

                if requested_total > product["stock"]:
                    raise ValueError(
                        f"Only {product['stock']} units of "
                        f"{product['name']} are available. "
                        f"You already have {existing_quantity} "
                        f"in your cart."
                    )

        # Gemini fallback only when local recognition
        # cannot identify a product order.
        else:

            try:
                result = extract_order_items(
                    user_message,
                    products
                )

            except Exception as gemini_error:

                print("Gemini fallback unavailable:", gemini_error)

                return {
                    "success": False,
                    "message": (
                        "I couldn't identify the product automatically. "
                        "Please send the exact product name and quantity."
                    )
                }

        if result["intent"] != "place_order":
            return {
                "success": False,
                "message": (
                    "I couldn't identify a product order. "
                    "Please tell me which product you'd like."
                )
            }

        cart = session["data"].get("cart", [])

        updated_cart = [
            {
                "sku": item["sku"],
                "quantity": item["quantity"]
            }
            for item in cart
        ]

        # Combine products with the same SKU.
        for new_item in result["items"]:

            existing = next(
                (
                    item for item in updated_cart
                    if item["sku"] == new_item["sku"]
                ),
                None
            )

            if existing:
                existing["quantity"] += new_item["quantity"]

            else:
                updated_cart.append(new_item.copy())

        # Validate stock and calculate totals.
        summary = []
        total = 0

        for item in updated_cart:

            product = next(
                (
                    p for p in products
                    if p["sku"] == item["sku"]
                ),
                None
            )

            if product is None:
                raise ValueError(
                    "A product in your cart no longer exists."
                )

            if item["quantity"] > product["stock"]:
                raise ValueError(
                    f"Only {product['stock']} units of "
                    f"{product['name']} are available."
                )

            subtotal = product["price"] * item["quantity"]
            total += subtotal

            summary.append(
                f"{product['name']} x {item['quantity']} "
                f"= Rs. {subtotal:.2f}"
            )

        # Save updated cart.
        session["data"]["cart"] = updated_cart

        save_session(
            phone,
            "shopping",
            session["data"]
        )

        message = "Your shopping cart:\n\n"
        message += "\n".join(summary)
        message += f"\n\nTotal: Rs. {total:.2f}"
        message += (
            "\n\nYou can add more products "
            "or type 'checkout'."
        )

        return {
            "success": True,
            "message": message
        }

    except Exception as error:

        print("WhatsApp cart error:", error)

        return {
            "success": False,
            "message": str(error)
        }


def get_cart_message(phone):
    """Display the customer's saved shopping cart."""

    session = get_session(phone)
    cart = session["data"].get("cart", [])

    if not cart:
        return "Your shopping cart is empty. Please add a product first."

    products = get_all_products()
    summary = []
    total = 0

    for item in cart:
        product = next(
            (p for p in products if p["sku"] == item["sku"]),
            None
        )

        if product is None:
            return "A product in your cart is no longer available."

        subtotal = product["price"] * item["quantity"]
        total += subtotal

        summary.append(
            f"{product['name']} x {item['quantity']} "
            f"= Rs. {subtotal:.2f}"
        )

    message = "Your shopping cart:\n\n"
    message += "\n".join(summary)
    message += f"\n\nTotal: Rs. {total:.2f}"
    message += "\n\nYou can add more products or type 'checkout'."

    return message


# ============================================================
# CHECKOUT
# ============================================================

def start_checkout(phone):
    """Begin the WhatsApp checkout process."""

    session = get_session(phone)
    cart = session["data"].get("cart", [])

    if not cart:
        return (
            "Your cart is empty. "
            "Please add a product first."
        )

    session["data"]["checkout"] = {
        "checkout_id": str(uuid.uuid4())
    }

    save_session(
        phone,
        "awaiting_name",
        session["data"]
    )

    return (
        "Let's complete your order!\n\n"
        "Please enter your full name."
    )

def save_customer_name(phone, customer_name):
    """Save the customer's name during checkout."""

    customer_name = customer_name.strip()

    if len(customer_name) < 2:
        return "Please enter a valid full name."

    session = get_session(phone)

    if session["state"] != "awaiting_name":
        return "Please type 'checkout' to begin checkout."

    session["data"]["checkout"]["customer_name"] = customer_name

    save_session(
        phone,
        "awaiting_address",
        session["data"]
    )

    return (
        f"Thank you, {customer_name}!\n\n"
        "Now please enter your complete delivery address."
    )


def save_delivery_address(phone, address):
    """Save the customer's delivery address."""

    address = address.strip()

    if len(address) < 8:
        return "Please enter a more complete delivery address."

    session = get_session(phone)

    if session["state"] != "awaiting_address":
        return "Please complete the previous checkout step first."

    session["data"]["checkout"]["delivery_address"] = address

    save_session(
        phone,
        "awaiting_confirmation",
        session["data"]
    )

    return build_order_summary(phone)


# ============================================================
# ORDER SUMMARY
# ============================================================

def build_order_summary(phone):
    """Build the final order summary."""

    session = get_session(phone)

    products = get_all_products()
    cart = session["data"].get("cart", [])
    checkout = session["data"].get("checkout", {})

    summary = ["Please review your order:\n"]

    total = 0

    for item in cart:

        product = next(
            (
                p for p in products
                if p["sku"] == item["sku"]
            ),
            None
        )

        if product is None:
            return (
                "Sorry, a product in your cart "
                "is no longer available."
            )

        subtotal = product["price"] * item["quantity"]
        total += subtotal

        summary.append(
            f"{product['name']} x {item['quantity']} "
            f"= Rs. {subtotal:.2f}"
        )

    summary.append(f"\nTotal: Rs. {total:.2f}")

    summary.append(
        f"\nName: {checkout.get('customer_name', '')}"
    )

    summary.append(
        f"Delivery Address: "
        f"{checkout.get('delivery_address', '')}"
    )

    summary.append(
        "\n\nReply YES to confirm your order or NO to cancel."
    )

    return "\n".join(summary)


# ============================================================
# ORDER CONFIRMATION
# ============================================================

def confirm_whatsapp_order(phone):
    """Create an order after explicit customer confirmation."""

    session = get_session(phone)

    if session["state"] != "awaiting_confirmation":
        return "There is no order waiting for confirmation."

    checkout = session["data"].get("checkout", {})
    cart = session["data"].get("cart", [])

    customer_name = checkout.get("customer_name")
    delivery_address = checkout.get("delivery_address")
    checkout_id = checkout.get("checkout_id")

    if (
        not customer_name
        or not delivery_address
        or not cart
        or not checkout_id
    ):
        return (
            "Your checkout information is incomplete. "
            "Please start checkout again."
        )

    # Atomically claim checkout.
    conn = get_connection()

    try:
        cursor = conn.execute("""
            UPDATE whatsapp_sessions
            SET state = 'processing',
                updated_at = CURRENT_TIMESTAMP
            WHERE phone = ?
            AND state = 'awaiting_confirmation'
        """, (phone,))

        conn.commit()

        if cursor.rowcount != 1:
            return (
                "Your order is already being processed "
                "or there is no pending confirmation."
            )

    finally:
        conn.close()

    try:
        order_number = create_order(
            customer_name=customer_name,
            phone=phone,
            items=cart,
            delivery_address=delivery_address,
            checkout_id=checkout_id
        )

        clear_session(phone)

        return (
            "Your order has been placed successfully!\n\n"
            f"Order Number: {order_number}\n"
            f"Customer: {customer_name}\n\n"
            "Your order status is Pending.\n"
            "Thank you for shopping with us!"
        )

    except Exception as error:

        print("WhatsApp order creation error:", error)

        conn = get_connection()

        try:
            conn.execute("""
                UPDATE whatsapp_sessions
                SET state = 'awaiting_confirmation',
                    updated_at = CURRENT_TIMESTAMP
                WHERE phone = ?
                AND state = 'processing'
            """, (phone,))

            conn.commit()

        finally:
            conn.close()

        return (
            "Sorry, we couldn't place your order. "
            "Stock may have changed. Please try again."
        )


# ============================================================
# CANCEL CHECKOUT
# ============================================================

def cancel_whatsapp_checkout(phone):
    """Cancel checkout while preserving the shopping cart."""

    session = get_session(phone)

    if session["state"] not in [
        "awaiting_name",
        "awaiting_address",
        "awaiting_confirmation"
    ]:
        return "There is no active checkout to cancel."

    session["data"].pop("checkout", None)

    save_session(
        phone,
        "shopping",
        session["data"]
    )

    return (
        "Your checkout has been cancelled.\n\n"
        "Your shopping cart is still saved.\n"
        "You can continue shopping or type 'checkout' again."
    )
# ============================================================
# INTERRUPTED CHECKOUT RECOVERY
# ============================================================

def recover_interrupted_checkouts():
    """
    Recover checkout sessions left in processing after
    an application restart.

    Existing orders are recognized by checkout_id.
    Uncommitted orders are returned to confirmation.
    """

    conn = get_connection()

    recovered = 0
    retryable = 0
    unresolved = 0

    try:
        conn.execute("BEGIN IMMEDIATE")

        sessions = conn.execute("""
            SELECT phone, session_data
            FROM whatsapp_sessions
            WHERE state = 'processing'
        """).fetchall()

        for session in sessions:

            phone = session["phone"]

            try:
                data = json.loads(session["session_data"])
            except (json.JSONDecodeError, TypeError):
                unresolved += 1
                continue

            checkout = data.get("checkout", {})
            checkout_id = checkout.get("checkout_id")
            cart = data.get("cart", [])

            customer_name = checkout.get("customer_name")
            delivery_address = checkout.get("delivery_address")

            # Do not modify incomplete or unidentified sessions.
            if not checkout_id:
                unresolved += 1
                continue

            # Check whether this checkout already created an order.
            existing_order = conn.execute("""
                SELECT order_number
                FROM orders
                WHERE checkout_id = ?
            """, (checkout_id,)).fetchone()

            if existing_order:

                # Order exists: remove the completed session.
                conn.execute("""
                    DELETE FROM whatsapp_sessions
                    WHERE phone = ?
                    AND state = 'processing'
                """, (phone,))

                recovered += 1

                print(
                    "Recovered completed checkout:",
                    existing_order["order_number"]
                )

            elif customer_name and delivery_address and cart:

                # No order was committed.
                # Return the session to confirmation.
                conn.execute("""
                    UPDATE whatsapp_sessions
                    SET state = 'awaiting_confirmation',
                        updated_at = CURRENT_TIMESTAMP
                    WHERE phone = ?
                    AND state = 'processing'
                """, (phone,))

                retryable += 1

            else:
                unresolved += 1

        conn.commit()

        result = {
            "recovered": recovered,
            "retryable": retryable,
            "unresolved": unresolved
        }

        print("\n========== CHECKOUT RECOVERY ==========")
        print("Completed orders recovered:", recovered)
        print("Checkouts ready for confirmation:", retryable)
        print("Unresolved sessions:", unresolved)
        print("=======================================\n")

        return result

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()