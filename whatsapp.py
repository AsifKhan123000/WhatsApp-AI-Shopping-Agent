
import os
import requests
from dotenv import load_dotenv

load_dotenv()

ACCESS_TOKEN = os.getenv("WHATSAPP_ACCESS_TOKEN")
PHONE_NUMBER_ID = os.getenv("WHATSAPP_PHONE_NUMBER_ID")
API_VERSION = os.getenv("WHATSAPP_API_VERSION", "v25.0")

BASE_URL = f"https://graph.facebook.com/{API_VERSION}"


def send_whatsapp_message(to, message):
    """Send a text message using WhatsApp Cloud API."""

    if not ACCESS_TOKEN or not PHONE_NUMBER_ID:
        return {
            "success": False,
            "error": "WhatsApp API credentials are missing."
        }

    url = f"{BASE_URL}/{PHONE_NUMBER_ID}/messages"

    headers = {
        "Authorization": f"Bearer {ACCESS_TOKEN}",
        "Content-Type": "application/json"
    }

    payload = {
        "messaging_product": "whatsapp",
        "recipient_type": "individual",
        "to": to,
        "type": "text",
        "text": {
            "preview_url": False,
            "body": message
        }
    }

    try:
        response = requests.post(
            url,
            headers=headers,
            json=payload,
            timeout=30
        )

        if response.ok:
            return {
                "success": True,
                "data": response.json()
            }

        return {
            "success": False,
            "error": response.text
        }

    except requests.RequestException as error:
        return {
            "success": False,
            "error": str(error)
        }

def send_whatsapp_image(to, image_url, caption=None):
    """Send a product image using WhatsApp Cloud API."""

    if not ACCESS_TOKEN or not PHONE_NUMBER_ID:
        return {
            "success": False,
            "error": "WhatsApp API credentials are missing."
        }

    if not image_url or not image_url.startswith("https://"):
        return {
            "success": False,
            "error": "A public HTTPS image URL is required."
        }

    url = f"{BASE_URL}/{PHONE_NUMBER_ID}/messages"

    headers = {
        "Authorization": f"Bearer {ACCESS_TOKEN}",
        "Content-Type": "application/json"
    }

    image_data = {"link": image_url}

    if caption:
        image_data["caption"] = caption

    payload = {
        "messaging_product": "whatsapp",
        "recipient_type": "individual",
        "to": to,
        "type": "image",
        "image": image_data
    }

    try:
        response = requests.post(
            url,
            headers=headers,
            json=payload,
            timeout=30
        )

        if response.ok:
            return {
                "success": True,
                "data": response.json()
            }

        return {
            "success": False,
            "error": response.text
        }

    except requests.RequestException as error:
        return {
            "success": False,
            "error": str(error)
        }
