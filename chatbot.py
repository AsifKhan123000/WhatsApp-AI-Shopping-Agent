## chatbot.py
from products import get_all_products
from orders import create_order, track_order
from gemini import generate_response, extract_order_items


# Store the order awaiting customer confirmation
pending_order = None


def get_store_context():
    """Retrieve actual store information from SQLite."""

    products = get_all_products()

    if not products:
        return "The store currently has no products."

    context = "CURRENT STORE PRODUCT CATALOG:\n\n"

    for product in products:
        context += (
            f"Product: {product['name']}\n"
            f"SKU: {product['sku']}\n"
            f"Category: {product['category']}\n"
            f"Description: {product['description']}\n"
            f"Price: Rs. {product['price']:.2f}\n"
            f"Available stock: {product['stock']}\n\n"
        )

    return context


def shopping_assistant(user_message):
    """Answer normal shopping questions using Gemini."""

    if not user_message.strip():
        return "Please enter a message."

    return generate_response(
        user_message=user_message,
        context=get_store_context()
    )

def whatsapp_shopping_assistant(user_message):
    """Handle incoming WhatsApp shopping questions."""

    if not isinstance(user_message, str) or not user_message.strip():
        return "Please send a valid message."

    try:
        return shopping_assistant(user_message)
    except Exception as error:
        print("WhatsApp AI error:", error)
        return "Sorry, I'm having trouble processing your message. Please try again."

def show_products():
    """Display products from the database."""

    products = get_all_products()

    print("\n========== STORE PRODUCTS ==========")

    if not products:
        print("No products available.")
        return

    for product in products:
        print(
            f"\n{product['name']}"
            f"\nSKU: {product['sku']}"
            f"\nPrice: Rs. {product['price']:.2f}"
            f"\nStock: {product['stock']}"
        )


def save_pending_order(customer_name, phone, items):
    """Validate and prepare an order for confirmation."""

    global pending_order

    if pending_order is not None:
        print("Please confirm or cancel your existing order first.")
        return

    products = get_all_products()

    total = 0
    summary = []

    for item in items:

        product = next(
            (p for p in products if p["sku"] == item["sku"]),
            None
        )

        if product is None:
            raise ValueError("Unknown product.")

        quantity = item["quantity"]

        if not isinstance(quantity, int) or isinstance(quantity, bool) or quantity <= 0:
            raise ValueError("Invalid product quantity.")

        if quantity > product["stock"]:
            raise ValueError(
                f"Only {product['stock']} units of "
                f"{product['name']} are available."
            )

        subtotal = product["price"] * quantity
        total += subtotal

        summary.append(
            f"{product['name']} x {quantity} "
            f"= Rs. {subtotal:.2f}"
        )

    print("\n========== ORDER SUMMARY ==========")

    for line in summary:
        print(line)

    print(f"\nTotal: Rs. {total:.2f}")

    customer_name = customer_name.strip()
    phone = phone.strip()

    if not customer_name or not phone:
        raise ValueError("Customer name and phone are required.")

    pending_order = {
        "customer_name": customer_name,
        "phone": phone,
        "items": items
    }

    print("\nOrder prepared successfully.")
    print("Type 'yes' to confirm or 'no' to cancel.")


def prepare_order():
    """Allow customers to select products manually using SKUs."""

    if pending_order is not None:
        print("Please confirm or cancel your existing order first.")
        return

    products = get_all_products()

    if not products:
        print("No products are available.")
        return

    show_products()

    customer_name = input("\nEnter your name: ").strip()
    phone = input("Enter your phone number: ").strip()

    if not customer_name or not phone:
        print("Name and phone number are required.")
        return

    items = []

    while True:

        sku = input(
            "\nEnter product SKU (or 'done' to finish): "
        ).strip().upper()

        if sku == "DONE":
            break

        product = next(
            (p for p in products if p["sku"] == sku),
            None
        )

        if product is None:
            print("Product not found. Please check the SKU.")
            continue

        try:
            quantity = int(input("Enter quantity: "))

            if quantity <= 0:
                print("Quantity must be greater than zero.")
                continue

            existing = next(
                (item for item in items if item["sku"] == sku),
                None
            )

            current_quantity = existing["quantity"] if existing else 0

            if current_quantity + quantity > product["stock"]:
                print(
                    f"Only {product['stock']} units are available."
                )
                continue

            if existing:
                existing["quantity"] += quantity
            else:
                items.append({
                    "sku": sku,
                    "quantity": quantity
                })

            print("Product added to your order.")

        except ValueError:
            print("Please enter a valid whole number.")

    if not items:
        print("Your order is empty.")
        return

    try:
        save_pending_order(customer_name, phone, items)
    except ValueError as error:
        print("Unable to prepare order:", error)


def prepare_ai_order(user_message):
    """Extract products and quantities from natural language."""

    if pending_order is not None:
        print("Please confirm or cancel your existing order first.")
        return

    products = get_all_products()

    try:
        result = extract_order_items(user_message, products)

        if result["intent"] != "place_order":
            print("I couldn't identify a clear order request.")
            return

        # Combine duplicate product SKUs.
        merged_items = {}

        for item in result["items"]:
            sku = item["sku"]
            merged_items[sku] = (
                merged_items.get(sku, 0) + item["quantity"]
            )

        items = [
            {"sku": sku, "quantity": quantity}
            for sku, quantity in merged_items.items()
        ]

        customer_name = input("\nEnter your name: ").strip()
        phone = input("Enter your phone number: ").strip()

        if not customer_name or not phone:
            print("Customer details are required.")
            return

        save_pending_order(customer_name, phone, items)

    except Exception as error:
        print("\nUnable to prepare AI order:", error)


def confirm_order():
    """Create an order only after customer confirmation."""

    global pending_order

    if pending_order is None:
        print("There is no order waiting for confirmation.")
        return

    try:
        order_number = create_order(
            customer_name=pending_order["customer_name"],
            phone=pending_order["phone"],
            items=pending_order["items"]
        )

        print("\nYour order has been placed successfully!")

        pending_order = None

        track_order(order_number)

    except Exception as error:
        print("\nOrder could not be placed:", error)
        pending_order = None


def cancel_order():
    """Cancel the pending order without changing inventory."""

    global pending_order

    if pending_order is None:
        print("There is no pending order.")
        return

    pending_order = None

    print("Order cancelled. No inventory was changed.")


def start_chat():

    print("\n===================================")
    print("       AI SHOPPING ASSISTANT")
    print("       Powered by Gemini")
    print("===================================")

    print("\nWelcome! How can I help you today?")

    print("\nCommands:")
    print("  products  - View products")
    print("  order     - Manual order using SKU")
    print("  confirm   - Confirm pending order")
    print("  cancel    - Cancel pending order")
    print("  exit      - End conversation")

    while True:

        user_message = input("\nCustomer: ").strip()

        command = user_message.lower()

        if command in ["exit", "quit", "bye"]:
            print("\nAI Assistant: Thank you for visiting our store!")
            break

        elif pending_order is not None:

            if command in ["yes", "confirm"]:
                confirm_order()

            elif command in ["no", "cancel"]:
                cancel_order()

            else:
                print(
                    "Please type 'yes' to confirm or 'no' to cancel."
                )

        elif command == "products":
            show_products()

        elif command == "order":
            prepare_order()

        else:
            prepare_ai_order(user_message)


if __name__ == "__main__":
    start_chat()
