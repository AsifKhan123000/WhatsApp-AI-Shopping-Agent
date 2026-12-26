## gemini.py
import os
import json
from dotenv import load_dotenv
from google import genai


# Load environment variables
load_dotenv()

API_KEY = os.getenv("GEMINI_API_KEY")
MODEL_NAME = os.getenv(
    "GEMINI_MODEL",
    "gemini-3.8-flash"
)

# Initialize Gemini client
client = None

if API_KEY:
    retry_options = genai.types.HttpRetryOptions(
        attempts=4,
        initial_delay=2.0,
        max_delay=30.0,
        http_status_codes=[408, 429, 500, 502, 503, 504]
    )

    client = genai.Client(
        api_key=API_KEY,
        http_options=genai.types.HttpOptions(
            retry_options=retry_options
        )
    )


# AI assistant instructions

SYSTEM_INSTRUCTION = """
You are an intelligent eCommerce shopping assistant.

You help customers shop from our online store.

LANGUAGES:
- Support English.
- Support Urdu.
- Support Roman Urdu.
- Respond in the customer's language.

PRODUCT RULES:
1. Use only the supplied store catalog.
2. Never invent product names.
3. Never invent prices.
4. Never invent stock quantities.
5. If a product is unavailable, explain that politely.
6. Recommend products based on the customer's needs.
7. Always use Pakistani Rupees (Rs.).

CUSTOMER SUPPORT:
- Be friendly and professional.
- Keep responses clear and helpful.
- Ask questions when customer requirements are unclear.

IMPORTANT:
You can answer product questions, but you cannot
place orders or change inventory yourself.
Never claim an order has been placed.
"""


# Generate AI response
def generate_response(user_message, context=""):

    if not client:
        return "Gemini API key is missing. Please configure your .env file."

    if not user_message.strip():
        return "Please enter a message."

    prompt = f"""
{SYSTEM_INSTRUCTION}

STORE INFORMATION:
{context}

CUSTOMER MESSAGE:
{user_message}

Respond helpfully and naturally.
"""

    try:

        response = client.models.generate_content(
            model=MODEL_NAME,
            contents=prompt
        )

        if response.text:
            return response.text.strip()

        return "Sorry, I could not generate a response."

    except Exception as error:

        print("Gemini API Error:", error)

        return (
            "Sorry, I am temporarily unable to respond. "
            "Please try again."
        )


# Test Gemini integration
if __name__ == "__main__":

    print("GEMINI AI SHOPPING ASSISTANT")
    print("-" * 40)

    question = input("Customer: ")

    answer = generate_response(question)

    print("\nAI Assistant:", answer)


def extract_order_items(user_message, products):
    """
    Use Gemini to identify products and quantities
    from a customer's natural-language order request.
    """

    if not client:
        raise RuntimeError("Gemini API key is missing.")

    if not products:
        raise ValueError("The product catalog is empty.")

    catalog = [
        {
            "name": product["name"],
            "sku": product["sku"]
        }
        for product in products
    ]

    prompt = f"""
You are an eCommerce order-understanding assistant.

Identify whether the customer is requesting to place an order.

AVAILABLE PRODUCTS:
{json.dumps(catalog, ensure_ascii=False)}

CUSTOMER MESSAGE:
{user_message}

RULES:
1. Only select products from the available catalog.
2. Never invent product names or SKUs.
3. Extract the quantity requested for each product.
4. If quantity is not specified, use 1.
5. If the customer is only asking a question, do not treat it as an order.
6. If the product is ambiguous or unavailable, do not guess.
7. Return only valid JSON. No Markdown or explanations.

REQUIRED JSON FORMAT:

For an order:
{{
    "intent": "place_order",
    "items": [
        {{"sku": "SKU001", "quantity": 2}}
    ]
}}

For a normal question or unclear request:
{{
    "intent": "not_order",
    "items": []
}}
"""

    try:
        response = client.models.generate_content(
            model=MODEL_NAME,
            contents=prompt
        )

        raw_text = (response.text or "").strip()

        # Extract the JSON object
        start = raw_text.find("{")

        if start == -1:
            raise ValueError("Gemini did not return valid JSON.")

        result, _ = json.JSONDecoder().raw_decode(
            raw_text[start:]
        )

        if not isinstance(result, dict):
            raise ValueError("Invalid response structure.")

        if result.get("intent") not in ["place_order", "not_order"]:
            raise ValueError("Invalid order intent.")

        items = result.get("items")

        if not isinstance(items, list):
            raise ValueError("Invalid order items.")

        if result["intent"] == "not_order":
            return {"intent": "not_order", "items": []}

        valid_skus = {product["sku"] for product in products}
        validated_items = []

        for item in items:

            if not isinstance(item, dict):
                raise ValueError("Invalid product information.")

            sku = item.get("sku")
            quantity = item.get("quantity")

            if sku not in valid_skus:
                raise ValueError("Gemini selected an unknown product.")

            if (
                not isinstance(quantity, int)
                or isinstance(quantity, bool)
                or quantity <= 0
            ):
                raise ValueError("Invalid product quantity.")

            validated_items.append({
                "sku": sku,
                "quantity": quantity
            })

        if not validated_items:
            raise ValueError("No valid products were identified.")

        return {
            "intent": "place_order",
            "items": validated_items
        }

    except Exception as error:
        print("Order extraction error:", error)
        raise
