from database import get_connection

phone = "TEST_CHECKOUT_RECOVERY_001"

# Create a temporary processing session
conn = get_connection()

try:
    conn.execute(
        "DELETE FROM whatsapp_sessions WHERE phone = ?",
        (phone,)
    )

    conn.execute(
        """
        INSERT INTO whatsapp_sessions (phone, state, session_data)
        VALUES (?, ?, ?)
        """,
        (phone, "processing", '{"cart": []}')
    )

    conn.commit()

    print("Temporary processing session created.")

finally:
    conn.close()


# Simulate application restart by opening a new database connection
conn = get_connection()

try:
    row = conn.execute(
        """
        SELECT state
        FROM whatsapp_sessions
        WHERE phone = ?
        """,
        (phone,)
    ).fetchone()

    print("Session state after simulated restart:", row["state"])

finally:
    conn.close()


# Clean up test session
conn = get_connection()

try:
    conn.execute(
        "DELETE FROM whatsapp_sessions WHERE phone = ?",
        (phone,)
    )
    conn.commit()
    print("Temporary test session cleaned up.")

finally:
    conn.close()