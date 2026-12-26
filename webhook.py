
import os
import hmac
import hashlib
import traceback
from orders import track_order
from flask import Flask, request
from dotenv import load_dotenv

from whatsapp import send_whatsapp_message
from products import get_all_products

from database import (
    get_message_status,
    mark_message_processed,
    update_message_status,
)

from whatsapp_orders import (
    get_session,
    add_items_to_cart,
    start_checkout,
    save_customer_name,
    save_delivery_address,
    confirm_whatsapp_order,
    cancel_whatsapp_checkout,
    recover_interrupted_checkouts,
)

load_dotenv()

app = Flask(__name__)

VERIFY_TOKEN = os.getenv("WHATSAPP_VERIFY_TOKEN")
APP_SECRET = os.getenv("WHATSAPP_APP_SECRET")


# 1. Meta webhook verification
@app.route("/webhook", methods=["GET"])
def verify_webhook():

    mode = request.args.get("hub.mode")
    token = request.args.get("hub.verify_token")
    challenge = request.args.get("hub.challenge")

    if mode == "subscribe" and token == VERIFY_TOKEN:
        return challenge, 200

    return "Verification failed", 403


# 2. Verify Meta request signature
def verify_signature(payload, signature):

    if not APP_SECRET or not signature:
        return False

    expected_signature = "sha256=" + hmac.new(
        APP_SECRET.encode("utf-8"),
        payload,
        hashlib.sha256
    ).hexdigest()

    return hmac.compare_digest(expected_signature, signature)


# 3. Display customer's shopping cart
def get_cart_message(phone):

    session = get_session(phone)
    cart = session["data"].get("cart", [])

    if not cart:
        return "Your shopping cart is empty."

    products = get_all_products()

    lines = ["Your shopping cart:\n"]
    total = 0

    for item in cart:

        product = next(
            (p for p in products if p["sku"] == item["sku"]),
            None
        )

        if product is None:
            lines.append(
                "A product in your cart is no longer available."
            )
            continue

        subtotal = product["price"] * item["quantity"]
        total += subtotal

        lines.append(
            f"{product['name']} x {item['quantity']} "
            f"= Rs. {subtotal:.2f}"
        )

    lines.append(f"\nTotal: Rs. {total:.2f}")
    lines.append("\nType 'checkout' to continue.")

    return "\n".join(lines)


# 4. Process customer messages



def process_customer_message(phone, message_text):

    text = message_text.strip()
    command = text.lower()

    session = get_session(phone)
    state = session["state"]

    # Handle greetings without using Gemini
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
            "Assalamualaikum! Welcome to our store. 👋\n\n"
            "I can help you:\n"
            "• Browse products\n"
            "• Add products to your cart\n"
            "• View your cart\n"
            "• Place an order\n"
            "• Track your orders\n\n"
            "Type a product name to get started, "
            "or type CART to view your cart."
        )

    # Cancel checkout
    if command in ["cancel", "cancel checkout"]:
        return cancel_whatsapp_checkout(phone)

    # Collect customer name
    if state == "awaiting_name":
        return save_customer_name(phone, text)

    # Collect delivery address
    if state == "awaiting_address":
        return save_delivery_address(phone, text)

    # Confirm or reject order
    if state == "awaiting_confirmation":

        if command in ["yes", "confirm", "confirm order"]:
            return confirm_whatsapp_order(phone)

        if command in ["no", "cancel order"]:
            return cancel_whatsapp_checkout(phone)

        return (
            "Please reply YES to place your order "
            "or NO to cancel checkout."
        )

    # Start checkout
    if command in ["checkout", "check out"]:
        return start_checkout(phone)

    # Display cart
    if command in ["cart", "view cart", "show cart"]:
        return get_cart_message(phone)

    # Track order without Gemini
    if command.startswith("track "):

        order_number = text[6:].strip()

        if not order_number:
            return "Please provide an order number.\nExample: track ORD-XXXXXXXX"

        order = track_order(order_number)

        if not order:
            return (
                f"Sorry, order {order_number} was not found. "
                "Please check your order number."
            )

        return (
            f"Order Tracking Information\n\n"
            f"Order Number: {order_number}\n"
            f"Status: {order['status']}\n"
        )

    # Identify and add product requests
    result = add_items_to_cart(phone, text)

    return result["message"]


# 5. Process an individual WhatsApp message
def handle_incoming_message(message):

    sender = message.get("from", "")
    message_id = message.get("id", "")
    message_type = message.get("type", "")

    # Ignore non-text messages
    if message_type != "text":
        print("Ignoring non-text WhatsApp message.")
        return

    # Validate sender and message ID
    if not sender or not message_id:
        print("Ignoring message without sender or ID.")
        return

    message_text = message.get(
        "text", {}
    ).get("body", "").strip()

    if not message_text:
        print("Ignoring empty WhatsApp message.")
        return

    # Check existing message status
    existing_status = get_message_status(message_id)

    if existing_status is not None:

        print(
            "Duplicate message ignored:",
            message_id,
            "| Status:",
            existing_status
        )

        return

    # Atomically register the message
    if not mark_message_processed(message_id):

        print("Duplicate message ignored:", message_id)
        return

    print("\n========== NEW WHATSAPP MESSAGE ==========")
    print("Customer Number:", sender)
    print("Message:", message_text)
    print("Message ID:", message_id)

    # Process customer message
    try:

        reply = process_customer_message(
            sender,
            message_text
        )

        print("\nAssistant:", reply)

    except Exception as error:

        print("MESSAGE PROCESSING FAILED:", error)
        traceback.print_exc()

        try:
            update_message_status(message_id, "failed")
        except Exception:
            print("Could not update failed message status.")
            traceback.print_exc()

        return

    # Mark business processing complete BEFORE sending reply.
    # This prevents duplicate order creation if sending fails.
    try:

        updated = update_message_status(
            message_id,
            "completed"
        )

        if not updated:
            print("WARNING: Could not mark message completed.")
            return

    except Exception as error:

        print("Could not save completed message status:", error)
        traceback.print_exc()

        # Do not repeat the business operation automatically.
        return

    # Send WhatsApp reply
    try:

        send_result = send_whatsapp_message(
            sender,
            reply
        )

        if send_result.get("success"):

            print("WhatsApp API accepted the message.")

            sent_messages = send_result.get(
                "data", {}
            ).get("messages", [])

            if sent_messages:
                print(
                    "WhatsApp Message ID:",
                    sent_messages[0].get("id")
                )

        else:

            print("WHATSAPP MESSAGE FAILED!")

            print(
                "Meta API Error:",
                send_result.get("error", "Unknown error")
            )

            print(
                "Business processing remains completed. "
                "Do not replay this message automatically."
            )

    except Exception as error:

        print("WHATSAPP SENDING ERROR:", error)
        traceback.print_exc()

        print(
            "Business processing remains completed. "
            "Do not replay this message automatically."
        )

    print("Message processing status: completed")
    print("==========================================\n")


# 6. Receive WhatsApp messages
@app.route("/webhook", methods=["POST"])
def receive_message():

    raw_body = request.get_data()
    signature = request.headers.get("X-Hub-Signature-256")

    # Verify Meta signature
    if not verify_signature(raw_body, signature):
        return "Invalid signature", 403

    # Validate JSON
    data = request.get_json(silent=True)

    if not data:
        return "Invalid JSON", 400

    try:

        for entry in data.get("entry", []):

            for change in entry.get("changes", []):

                value = change.get("value", {})
                messages = value.get("messages", [])

                for message in messages:

                    try:
                        handle_incoming_message(message)

                    except Exception as error:

                        print(
                            "Individual message handling error:",
                            error
                        )
                        traceback.print_exc()

    except Exception as error:

        print("Webhook processing error:", error)
        traceback.print_exc()

    return "EVENT_RECEIVED", 200


# 7. Start Flask server
if __name__ == "__main__":
    recover_interrupted_checkouts()

    app.run(
        host="0.0.0.0",
        port=5000,
        debug=False
    )