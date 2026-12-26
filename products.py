## products.py
import sqlite3
from database import get_connection


# 1. Add a new product
def add_product(sku, name, description, price, stock, category):

    if price < 0 or stock < 0:
        raise ValueError("Price and stock cannot be negative.")

    conn = get_connection()

    try:
        conn.execute("""
            INSERT INTO products
            (sku, name, description, price, stock, category)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (sku, name, description, price, stock, category))

        conn.commit()
        print(f"Product '{name}' added successfully!")
        return True

    except sqlite3.IntegrityError:
        print("Error: This SKU already exists.")
        return False

    finally:
        conn.close()


# 2. Search products by name or SKU
def search_products(keyword):

    conn = get_connection()

    try:
        results = conn.execute("""
            SELECT * FROM products
            WHERE name LIKE ? OR sku LIKE ?
            ORDER BY name
        """, (f"%{keyword}%", f"%{keyword}%")).fetchall()

        return results

    finally:
        conn.close()


# 3. Get a product using its SKU
def get_product_by_sku(sku):

    conn = get_connection()

    try:
        return conn.execute("""
            SELECT * FROM products WHERE sku = ?
        """, (sku,)).fetchone()

    finally:
        conn.close()


# 4. Display all products
def get_all_products():

    conn = get_connection()

    try:
        return conn.execute("""
            SELECT * FROM products ORDER BY id DESC
        """).fetchall()

    finally:
        conn.close()


# 5. Check stock availability
def check_stock(sku):

    product = get_product_by_sku(sku)

    if product is None:
        print("Product not found.")
        return 0

    print(f"Product: {product['name']}")
    print(f"Available stock: {product['stock']}")

    return product["stock"]


# 6. Update product inventory
def update_stock(sku, new_stock):

    if new_stock < 0:
        raise ValueError("Stock cannot be negative.")

    conn = get_connection()

    try:
        cursor = conn.execute("""
            UPDATE products
            SET stock = ?
            WHERE sku = ?
        """, (new_stock, sku))

        conn.commit()

        if cursor.rowcount == 0:
            print("Product not found.")
            return False

        print("Inventory updated successfully!")
        return True

    finally:
        conn.close()


def update_product(sku, name, description, price, category):

    if not name.strip():
        raise ValueError("Product name is required.")

    if price < 0:
        raise ValueError("Price cannot be negative.")

    conn = get_connection()

    try:
        cursor = conn.execute("""
            UPDATE products
            SET name = ?,
                description = ?,
                price = ?,
                category = ?
            WHERE sku = ?
        """, (
            name.strip(),
            description.strip(),
            price,
            category.strip(),
            sku
        ))

        conn.commit()

        if cursor.rowcount == 0:
            return False

        return True

    finally:
        conn.close()

def delete_product(sku):

    conn = get_connection()

    try:
        conn.execute("BEGIN IMMEDIATE")

        product = conn.execute("""
            SELECT id FROM products
            WHERE sku = ?
        """, (sku,)).fetchone()

        if product is None:
            conn.rollback()
            return False, "Product not found."

        existing_orders = conn.execute("""
            SELECT COUNT(*) AS total
            FROM order_items
            WHERE product_id = ?
        """, (product["id"],)).fetchone()

        if existing_orders["total"] > 0:
            conn.rollback()
            return False, (
                "Cannot delete this product because it "
                "is associated with existing orders."
            )

        conn.execute("""
            DELETE FROM products
            WHERE sku = ?
        """, (sku,))

        conn.commit()

        return True, "Product deleted successfully."

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()

# 7. Display product catalog
def display_products():

    products = get_all_products()

    if not products:
        print("No products available.")
        return

    print("\n========== PRODUCT CATALOG ==========")

    for product in products:

        print(f"""
SKU: {product['sku']}
Name: {product['name']}
Category: {product['category']}
Price: Rs. {product['price']:.2f}
Stock: {product['stock']}
Description: {product['description']}
--------------------------------------
""")

    print(f"Total products: {len(products)}")


# Testing the product management module
if __name__ == "__main__":

    print("\nPRODUCT MANAGEMENT SYSTEM")

    add_product(
        "SKU001",
        "Wireless Headphones",
        "Bluetooth wireless headphones",
        3500,
        25,
        "Electronics"
    )

    add_product(
        "SKU002",
        "Smart Watch",
        "Smart watch with fitness tracking",
        5500,
        15,
        "Electronics"
    )

    add_product(
        "SKU003",
        "Laptop Backpack",
        "Water resistant laptop backpack",
        2200,
        30,
        "Accessories"
    )

    display_products()

    print("\nSEARCH RESULTS:")
    results = search_products("Smart")

    for product in results:
        print(product["name"], "-", product["price"])

    print("\nSTOCK CHECK:")
    check_stock("SKU001")

    print("\nINVENTORY UPDATE:")
    update_stock("SKU001", 20)

    print("\nFINAL PRODUCT CATALOG:")
    display_products()
