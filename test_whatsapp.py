
from whatsapp import send_whatsapp_message

# Use your own WhatsApp number in international format.
recipient = "923338795237"

result = send_whatsapp_message(
    recipient,
    "Hello! This message was sent from my Python WhatsApp AI Agent."
)

if result["success"]:
    print("SUCCESS: WhatsApp message sent!")
    print(result["data"])
else:
    print("FAILED:")
    print(result["error"])
