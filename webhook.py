
import os
import hmac
import hashlib
import traceback

from flask import Flask, request
from dotenv import load_dotenv

from orders import (
    track_order,
    cancel_customer_order
)

from whatsapp import send_whatsapp_message
from products import get_all_products
from gemini import generate_response

from database import (
    get_message_status,
    mark_message_processed,
    update_message_status,
)

from whatsapp_orders import (
    get_session,
    add_items_to_cart,
    get_cart_message,
    start_checkout,
    save_customer_name,
    save_delivery_address,
    confirm_whatsapp_order,
    cancel_whatsapp_checkout,
    recover_interrupted_checkouts,
    extract_order_items_locally,
)

load_dotenv()

app = Flask(__name__)

VERIFY_TOKEN = os.getenv("WHATSAPP_VERIFY_TOKEN")
APP_SECRET = os.getenv("WHATSAPP_APP_SECRET")


# ============================================================
# 1. PROCESS CUSTOMER MESSAGE
# ============================================================

def process_customer_message(phone, message_text):

    text = message_text.strip()
    command = text.lower()

    session = get_session(phone)
    state = session["state"]

    # --------------------------------------------------------
    # GREETINGS
    # --------------------------------------------------------

    greetings = [
        "hi",
        "hello",
        "hey",
        "salam",
        "assalamualaikum",
        "asalam o alaikum",
        "aoa",
        "good morning",
        "good afternoon",
        "good evening"
    ]

    if command in greetings:
        return (
            "Assalamualaikum! Welcome to our store.\n\n"
            "I can help you:\n"
            "- Browse products\n"
            "- Add products to your cart\n"
            "- View your cart\n"
            "- Place an order\n"
            "- Track your orders\n"
            "- Cancel an existing order\n\n"
            "Type BROWSE PRODUCTS to see our catalog, "
            "or CART to view your cart."
        )

    # --------------------------------------------------------
    # CANCEL CHECKOUT
    # --------------------------------------------------------

    if command in ["cancel", "cancel checkout"]:
        return cancel_whatsapp_checkout(phone)

    # --------------------------------------------------------
    # CANCEL AN EXISTING ORDER
    # --------------------------------------------------------

    if command.startswith("cancel "):

        parts = text.split(maxsplit=1)

        if len(parts) == 2 and parts[1].upper().startswith("ORD-"):

            order_number = parts[1].strip().upper()

            result = cancel_customer_order(
                order_number,
                phone
            )

            return result["message"]

    # --------------------------------------------------------
    # CHECKOUT CUSTOMER INFORMATION
    # --------------------------------------------------------

    if state == "awaiting_name":
        return save_customer_name(phone, text)

    if state == "awaiting_address":
        return save_delivery_address(phone, text)

    # --------------------------------------------------------
    # ORDER CONFIRMATION
    # --------------------------------------------------------

    if state == "awaiting_confirmation":

        if command in ["yes", "confirm", "confirm order"]:
            return confirm_whatsapp_order(phone)

        if command in ["no", "cancel order"]:
            return cancel_whatsapp_checkout(phone)

        return (
            "Please reply YES to place your order "
            "or NO to cancel checkout."
        )

    # --------------------------------------------------------
    # START CHECKOUT
    # --------------------------------------------------------

    if command in ["checkout", "check out"]:
        return start_checkout(phone)

    # --------------------------------------------------------
    # VIEW CART
    # --------------------------------------------------------

    if command in [
        "cart",
        "view cart",
        "show cart"
    ]:
        return get_cart_message(phone)

    # --------------------------------------------------------
    # BROWSE PRODUCTS
    # --------------------------------------------------------

    if command in [
        "browse products",
        "browse",
        "show products",
        "products",
        "catalog",
        "show catalog"
    ]:

        products = get_all_products()

        if not products:
            return "Sorry, no products are currently available."

        response = "Welcome to our product catalog!\n\n"

        for product in products:

            response += (
                f"Product: {product['name']}\n"
                f"Description: {product['description']}\n"
                f"Price: Rs. {product['price']}\n"
                f"Available Stock: {product['stock']}\n\n"
            )

        response += (
            "To purchase a product, type its name "
            "and quantity.\n"
            "Example: Add 2 Wireless Headphones"
        )

        return response

    # --------------------------------------------------------
    # TRACK ORDER
    # --------------------------------------------------------

    if command == "track" or command.startswith("track "):

        order_number = text[5:].strip()

        if not order_number:
            return (
                "Please provide an order number.\n"
                "Example: track ORD-XXXXXXXX"
            )

        order = track_order(order_number)

        if not order:
            return (
                f"Sorry, order {order_number} was not found. "
                "Please check your order number."
            )

        return (
            "Order Tracking Information\n\n"
            f"Order Number: {order_number}\n"
            f"Status: {order['status']}\n"
        )

    # ========================================================
    # 2. INTELLIGENT MESSAGE ROUTING
    # ========================================================

    products = get_all_products()

    # Detect clear product purchase requests locally.
    local_result = extract_order_items_locally(
        text,
        products
    )

    if local_result["intent"] == "place_order":

        result = add_items_to_cart(
            phone,
            text
        )

        return result["message"]

    # ========================================================
    # 3. PREPARE STORE CATALOG CONTEXT
    # ========================================================

    catalog_context = "\n".join(
        [
            f"Product: {product['name']}, "
            f"Description: {product['description']}, "
            f"Price: Rs. {product['price']}, "
            f"Available stock: {product['stock']}"
            for product in products
        ]
    )

    # ========================================================
    # 4. GEMINI AI CONVERSATION
    # ========================================================

    return generate_response(
        text,
        context=catalog_context
    )


# ============================================================
# 5. PROCESS AN INDIVIDUAL WHATSAPP MESSAGE
# ============================================================

def handle_incoming_message(message):

    sender = message.get("from", "")
    message_id = message.get("id", "")

    message_type = message.get("type")

    if message_type != "text":
        print("Ignored non-text message.")
        return

    message_text = (
        message.get("text", {}).get("body", "").strip()
    )

    if not sender or not message_id or not message_text:
        print("Invalid incoming message.")
        return

    # --------------------------------------------------------
    # CHECK DUPLICATE MESSAGE
    # --------------------------------------------------------

    existing_status = get_message_status(message_id)

    if existing_status:

        print(
            f"Duplicate message ignored: "
            f"{message_id} | Status: {existing_status}"
        )

        return

    # --------------------------------------------------------
    # REGISTER MESSAGE ATOMICALLY
    # --------------------------------------------------------

    registered = mark_message_processed(message_id)

    if not registered:
        print(f"Duplicate message ignored: {message_id}")
        return

    try:

        print("\n========== NEW WHATSAPP MESSAGE ==========")
        print("Customer Number:", sender)
        print("Message:", message_text)
        print("Message ID:", message_id)

        reply = process_customer_message(
            sender,
            message_text
        )

    except Exception as error:

        print("Message processing error:", error)
        traceback.print_exc()

        update_message_status(
            message_id,
            "failed"
        )

        return

    # --------------------------------------------------------
    # MARK COMPLETED BEFORE SENDING
    # --------------------------------------------------------

    completed = update_message_status(
        message_id,
        "completed"
    )

    if not completed:
        print("Could not update message status.")
        return

    # --------------------------------------------------------
    # SEND WHATSAPP RESPONSE
    # --------------------------------------------------------

    try:

        send_result = send_whatsapp_message(
            sender,
            reply
        )

        print("WhatsApp response:", send_result)

    except Exception as error:

        print("WhatsApp sending error:", error)
        traceback.print_exc()

    print("Message processing completed.")


# ============================================================
# 6. WEBHOOK VERIFICATION
# ============================================================

@app.route("/webhook", methods=["GET"])
def verify_webhook():

    mode = request.args.get("hub.mode")
    token = request.args.get("hub.verify_token")
    challenge = request.args.get("hub.challenge")

    if mode == "subscribe" and token == VERIFY_TOKEN:

        print("Webhook verified successfully.")
        return challenge, 200

    return "Verification failed", 403


# ============================================================
# 7. WEBHOOK MESSAGE RECEIVER
# ============================================================

@app.route("/webhook", methods=["POST"])
def receive_webhook():

    signature = request.headers.get(
        "X-Hub-Signature-256",
        ""
    )

    if APP_SECRET:

        expected_signature = (
            "sha256="
            + hmac.new(
                APP_SECRET.encode("utf-8"),
                request.get_data(),
                hashlib.sha256
            ).hexdigest()
        )

        if not hmac.compare_digest(
            signature,
            expected_signature
        ):

            print("Invalid webhook signature.")
            return "Invalid signature", 403

    data = request.get_json(silent=True)

    if not data:
        return "Invalid JSON", 400

    try:

        for entry in data.get("entry", []):

            for change in entry.get("changes", []):

                value = change.get("value", {})

                for message in value.get("messages", []):

                    handle_incoming_message(message)

    except Exception as error:

        print("Webhook error:", error)
        traceback.print_exc()

        return "Webhook processing error", 500

    return "EVENT_RECEIVED", 200


# ============================================================
# 8. APPLICATION STARTUP
# ============================================================

if __name__ == "__main__":

    print("Starting WhatsApp AI Shopping Assistant...")

    recover_interrupted_checkouts()

    app.run(
        host="0.0.0.0",
        port=5000,
        debug=False
    )
