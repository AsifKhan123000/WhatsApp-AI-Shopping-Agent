
import sqlite3
from pathlib import Path

# Database location
BASE_DIR = Path(__file__).resolve().parent
DATABASE_DIR = BASE_DIR / "database"
DATABASE_PATH = DATABASE_DIR / "store.db"


def get_connection():
    """Create and return a database connection."""
    DATABASE_DIR.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")

    return connection


def init_db():
    """Create required tables and safely migrate existing databases."""
    conn = get_connection()

    try:
        # 1. Products
        conn.execute("""
            CREATE TABLE IF NOT EXISTS products (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                sku TEXT UNIQUE NOT NULL,
                name TEXT NOT NULL,
                description TEXT,
                price REAL NOT NULL CHECK(price >= 0),
                stock INTEGER NOT NULL DEFAULT 0 CHECK(stock >= 0),
                category TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # Migrate products table to support product images
        product_columns = {
            row["name"]
            for row in conn.execute(
                "PRAGMA table_info(products)"
            ).fetchall()
        }

        if "image_url" not in product_columns:
            conn.execute(
                "ALTER TABLE products ADD COLUMN image_url TEXT"
            )

        # 2. Customers
        conn.execute("""
            CREATE TABLE IF NOT EXISTS customers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                phone TEXT UNIQUE NOT NULL,
                language TEXT DEFAULT 'English',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # 3. Orders
        conn.execute("""
            CREATE TABLE IF NOT EXISTS orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                order_number TEXT UNIQUE NOT NULL,
                customer_id INTEGER NOT NULL,
                total_amount REAL NOT NULL DEFAULT 0,
                status TEXT NOT NULL DEFAULT 'Pending',
                delivery_address TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (customer_id) REFERENCES customers(id)
            )
        """)

        # Migrate existing orders table
        order_columns = {
            row["name"]
            for row in conn.execute(
                "PRAGMA table_info(orders)"
            ).fetchall()
        }

        if "delivery_address" not in order_columns:
            conn.execute(
                "ALTER TABLE orders ADD COLUMN delivery_address TEXT"
            )

        # Add checkout_id for idempotent order creation
        if "checkout_id" not in order_columns:
            conn.execute(
                "ALTER TABLE orders ADD COLUMN checkout_id TEXT"
            )

        # Add delivery timestamp for return eligibility
        if "delivered_at" not in order_columns:
            conn.execute(
                "ALTER TABLE orders ADD COLUMN delivered_at TIMESTAMP"
            )

        # Ensure each checkout can create only one order
        conn.execute("""
            CREATE UNIQUE INDEX IF NOT EXISTS
            idx_orders_checkout_id
            ON orders(checkout_id)
            WHERE checkout_id IS NOT NULL
        """)

        # 4. Order items
        conn.execute("""
            CREATE TABLE IF NOT EXISTS order_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                order_id INTEGER NOT NULL,
                product_id INTEGER NOT NULL,
                quantity INTEGER NOT NULL CHECK(quantity > 0),
                unit_price REAL NOT NULL,
                FOREIGN KEY (order_id) REFERENCES orders(id),
                FOREIGN KEY (product_id) REFERENCES products(id)
            )
        """)

        # 5. Conversations
        conn.execute("""
            CREATE TABLE IF NOT EXISTS conversations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                customer_id INTEGER NOT NULL,
                role TEXT NOT NULL,
                message TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (customer_id) REFERENCES customers(id)
            )
        """)

        # 6. WhatsApp sessions
        conn.execute("""
            CREATE TABLE IF NOT EXISTS whatsapp_sessions (
                phone TEXT PRIMARY KEY,
                state TEXT NOT NULL DEFAULT 'idle',
                session_data TEXT NOT NULL DEFAULT '{}',
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # 7. Processed WhatsApp messages
        conn.execute("""
            CREATE TABLE IF NOT EXISTS processed_messages (
                message_id TEXT PRIMARY KEY,
                status TEXT NOT NULL DEFAULT 'processing',
                processed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # Migrate existing processed_messages table
        message_columns = {
            row["name"]
            for row in conn.execute(
                "PRAGMA table_info(processed_messages)"
            ).fetchall()
        }

        if "status" not in message_columns:
            conn.execute("""
                ALTER TABLE processed_messages
                ADD COLUMN status TEXT NOT NULL DEFAULT 'processing'
            """)

        # 8. Return requests
        conn.execute("""
            CREATE TABLE IF NOT EXISTS return_requests (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                order_id INTEGER NOT NULL,
                reason TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'Pending',
                requested_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                reviewed_at TIMESTAMP,
                admin_note TEXT,
                FOREIGN KEY (order_id) REFERENCES orders(id)
            )
        """)

        conn.commit()

        print("Database initialized successfully!")
        print("All eight tables are ready.")

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()


def is_message_processed(message_id):
    """Check whether a WhatsApp message ID already exists."""
    if not message_id:
        return False

    conn = get_connection()

    try:
        cursor = conn.execute(
            """
            SELECT 1
            FROM processed_messages
            WHERE message_id = ?
            """,
            (message_id,)
        )

        return cursor.fetchone() is not None

    finally:
        conn.close()


def mark_message_processed(message_id):
    """Register a new WhatsApp message with processing status."""
    if not message_id:
        return False

    conn = get_connection()

    try:
        cursor = conn.execute(
            """
            INSERT OR IGNORE INTO processed_messages
                (message_id, status)
            VALUES (?, 'processing')
            """,
            (message_id,)
        )

        conn.commit()

        return cursor.rowcount == 1

    finally:
        conn.close()


def update_message_status(message_id, status):
    """Update the processing status of a WhatsApp message."""

    allowed_statuses = ("processing", "completed", "failed")

    if not message_id:
        return False

    if status not in allowed_statuses:
        raise ValueError("Invalid message status.")

    conn = get_connection()

    try:
        cursor = conn.execute(
            """
            UPDATE processed_messages
            SET status = ?, processed_at = CURRENT_TIMESTAMP
            WHERE message_id = ?
            """,
            (status, message_id)
        )

        conn.commit()

        return cursor.rowcount == 1

    finally:
        conn.close()


def get_message_status(message_id):
    """Get the current status of a WhatsApp message."""

    if not message_id:
        return None

    conn = get_connection()

    try:
        cursor = conn.execute(
            """
            SELECT status
            FROM processed_messages
            WHERE message_id = ?
            """,
            (message_id,)
        )

        row = cursor.fetchone()

        return row["status"] if row else None

    finally:
        conn.close()


if __name__ == "__main__":
    init_db()
