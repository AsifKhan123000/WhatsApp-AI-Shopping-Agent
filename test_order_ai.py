## test_order_ai.py
from products import get_all_products
from gemini import extract_order_items

print("\nAI ORDER UNDERSTANDING TEST")
print("=" * 40)

products = get_all_products()

message = input("\nCustomer: ")

try:
    result = extract_order_items(message, products)

    print("\nGEMINI EXTRACTION RESULT:")
    print(result)

except Exception as error:
    print("\nTest failed:", error)
