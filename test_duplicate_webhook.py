
from unittest.mock import patch

from database import get_message_status
from webhook import handle_incoming_message

message_id = "TEST_T21_DUPLICATE_WEBHOOK_001"

message = {
    "from": "TEST_CUSTOMER_T21",
    "id": message_id,
    "type": "text",
    "text": {
        "body": "hi"
    }
}

try:
    with patch(
        "webhook.process_customer_message",
        return_value="Test reply"
    ) as mock_process:

        with patch(
            "webhook.send_whatsapp_message"
        ) as mock_send:

            print("\n--- First delivery ---")
            handle_incoming_message(message)

            print("\n--- Duplicate delivery ---")
            handle_incoming_message(message)

            print("\n--- Verification ---")

            print(
                "Processing calls:",
                mock_process.call_count
            )

            print(
                "WhatsApp send calls:",
                mock_send.call_count
            )

            print(
                "Final status:",
                get_message_status(message_id)
            )

            assert mock_process.call_count == 1
            assert mock_send.call_count == 1
            assert get_message_status(message_id) == "completed"

            print("\nT21 PASSED")

finally:
    from database import get_connection

    conn = get_connection()
    try:
        conn.execute(
            "DELETE FROM processed_messages WHERE message_id = ?",
            (message_id,)
        )
        conn.commit()
    finally:
        conn.close()
