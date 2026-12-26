import streamlit as st
import os
from products import (
    get_all_products, add_product, update_product, update_stock,
    delete_product, get_product_by_sku
)
from orders import (
    get_all_orders,
    create_order,
    get_order_details,
    update_order_status,
    get_all_return_requests,
    review_return_request
)
from chatbot import shopping_assistant
from gemini import extract_order_items
from database import init_db

# Create missing tables and safely migrate existing databases.
init_db()


# ---------- Page setup ----------


st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=Orbitron:wght@600;700&display=swap');

/* ==============================
   GLOBAL DESIGN
============================== */

:root {
    --bg: #07111f;
    --surface: #102238;
    --surface-light: #152b43;
    --accent: #22d3ee;
    --text: #e6f1ff;
    --muted: #94a3b8;
    --border: rgba(148, 163, 184, 0.16);
}

.stApp {
    background:
        radial-gradient(ellipse at 50% -15%, rgba(34,211,238,0.10), transparent 45%),
        #07111f;
    color: var(--text);
    font-family: 'Inter', sans-serif;
}

/* Main content */

.block-container {
    max-width: 1500px;
    padding-top: 2rem;
    padding-bottom: 3rem;
}

/* Headings */

h1, h2, h3 {
    color: #f8fafc !important;
    font-family: 'Inter', sans-serif !important;
    font-weight: 800 !important;
    letter-spacing: -0.7px;
}

h1 {
    font-size: 2.4rem !important;
}

h2 {
    font-size: 1.65rem !important;
}

h3 {
    font-size: 1.2rem !important;
}

/* Body text */

p, label, .stMarkdown {
    color: var(--text);
}

/* ==============================
   SIDEBAR
============================== */

section[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #0b1a2c, #07111f);
    border-right: 1px solid var(--border);
}

section[data-testid="stSidebar"] h1 {
    font-family: 'Orbitron', sans-serif !important;
    color: var(--accent) !important;
}

/* ==============================
   BUTTONS
============================== */

.stButton > button,
.stFormSubmitButton > button {
    background: linear-gradient(135deg, #22d3ee, #0891b2);
    color: #04111d;
    border: none;
    border-radius: 10px;
    font-weight: 700;
    padding: 0.55rem 1rem;
    transition: all 0.2s ease;
}

.stButton > button:hover,
.stFormSubmitButton > button:hover {
    background: linear-gradient(135deg, #67e8f9, #22d3ee);
    color: #04111d;
    border: none;
    box-shadow: 0 0 20px rgba(34,211,238,0.25);
    transform: translateY(-1px);
}

/* ==============================
   PRODUCT CARDS & CONTAINERS
============================== */

div[data-testid="stVerticalBlockBorderWrapper"] {
    background: rgba(16, 34, 56, 0.78);
    border: 1px solid var(--border);
    border-radius: 16px;
    transition: border-color 0.2s ease, box-shadow 0.2s ease;
}

div[data-testid="stVerticalBlockBorderWrapper"]:hover {
    border-color: rgba(34,211,238,0.45);
    box-shadow: 0 8px 30px rgba(0,0,0,0.20);
}

/* Product images */

div[data-testid="stImage"] img {
    border-radius: 12px;
}

/* ==============================
   METRICS
============================== */

div[data-testid="stMetric"] {
    background: linear-gradient(145deg, #102238, #0b1a2c);
    border: 1px solid var(--border);
    border-left: 3px solid var(--accent);
    border-radius: 12px;
    padding: 16px;
}

div[data-testid="stMetricLabel"] {
    color: var(--muted);
}

div[data-testid="stMetricValue"] {
    color: #f8fafc;
    font-weight: 800;
}

/* ==============================
   INPUTS
============================== */

.stTextInput input,
.stNumberInput input,
.stTextArea textarea {
    background: #0b1a2c !important;
    color: #f8fafc !important;
    border: 1px solid #294158 !important;
    border-radius: 9px !important;
}

.stSelectbox div[data-baseweb="select"] > div {
    background: #0b1a2c;
    border-color: #294158;
    border-radius: 9px;
}

/* ==============================
   TABS
============================== */

button[data-baseweb="tab"] {
    color: var(--muted);
    font-weight: 600;
}

button[data-baseweb="tab"][aria-selected="true"] {
    color: var(--accent);
}

/* ==============================
   TABLES
============================== */

div[data-testid="stDataFrame"] {
    border: 1px solid var(--border);
    border-radius: 12px;
    overflow: hidden;
}

/* ==============================
   CHAT
============================== */

div[data-testid="stChatMessage"] {
    background: rgba(16, 34, 56, 0.8);
    border: 1px solid var(--border);
    border-radius: 14px;
    padding: 12px;
}

/* ==============================
   DIVIDERS & CAPTIONS
============================== */

hr {
    border-color: var(--border);
}

.stCaption {
    color: var(--muted);
}

/* Remove unnecessary top decoration */

header[data-testid="stHeader"] {
    background: rgba(7, 17, 31, 0.85);
}
</style>
""", unsafe_allow_html=True)

st.session_state.setdefault("messages", [])
st.session_state.setdefault("pending_order", None)
st.session_state.setdefault("cart", {})

def notify_and_rerun(message):
    """Keep a success message visible after the page reloads."""
    st.session_state.flash = message
    st.rerun()

def display_product_image(product):
    """Display a product image from a local path or URL."""
    image_path = product["image_url"]

    if image_path and os.path.isfile(image_path):
        st.image(image_path, use_container_width=True)

    elif image_path and image_path.startswith("https://"):
        st.image(image_path, use_container_width=True)

    else:
        st.info("Product image not available.")
def add_reply(text):
    st.session_state.messages.append({"role": "assistant", "content": text})


def add_to_cart(sku, quantity):
    products = get_all_products()

    product = next(
        (p for p in products if p["sku"] == sku),
        None
    )

    if product is None:
        return False, "Product not found."

    if quantity <= 0:
        return False, "Quantity must be greater than zero."

    current_quantity = st.session_state.cart.get(sku, 0)
    new_quantity = current_quantity + quantity

    if new_quantity > product["stock"]:
        return False, f"Only {product['stock']} units are available."

    st.session_state.cart[sku] = new_quantity

    return True, f"{product['name']} added to cart."


def get_cart_details():
    products = get_all_products()
    catalog = {p["sku"]: p for p in products}

    cart_items = []
    total = 0

    for sku, quantity in st.session_state.cart.items():

        product = catalog.get(sku)

        if product is None:
            continue

        subtotal = product["price"] * quantity
        total += subtotal

        cart_items.append({
            "sku": sku,
            "name": product["name"],
            "price": product["price"],
            "quantity": quantity,
            "subtotal": subtotal,
            "stock": product["stock"]
        })

    return cart_items, total


if "flash" in st.session_state:
    st.toast(st.session_state.pop("flash"), icon="✅")


# ---------- Chat logic ----------

def build_order(requested, products):
    """Validate the requested items and return an order awaiting confirmation."""
    catalog = {p["sku"]: p for p in products}
    merged = {}

    for item in requested:
        sku, quantity = item["sku"], item["quantity"]
        if sku not in catalog:
            raise ValueError("A requested product was not found.")
        if type(quantity) is not int or quantity <= 0:
            raise ValueError("Invalid product quantity.")
        merged[sku] = merged.get(sku, 0) + quantity

    if not merged:
        raise ValueError("Please tell me which product and how many you want.")

    summary, total = [], 0

    for sku, quantity in merged.items():
        product = catalog[sku]
        if quantity > product["stock"]:
            raise ValueError(
                f"Only {product['stock']} units of {product['name']} are available."
            )
        subtotal = product["price"] * quantity
        total += subtotal
        summary.append(f"- {product['name']} x {quantity}: Rs. {subtotal:,.2f}")

    return {
        "items": [{"sku": s, "quantity": q} for s, q in merged.items()],
        "summary": summary,
        "total": total
    }



def looks_like_order_request(message):
    """Identify likely order requests without calling Gemini."""

    message = message.lower().strip()

    order_phrases = [
        "i want to buy",
        "i want to order",
        "i need to buy",
        "i need to order",
        "i'd like to buy",
        "i would like to buy",
        "i'd like to order",
        "i would like to order",
        "please order",
        "place an order for",
        "add to my order",
        "i'll take",
        "i will take",
        "buy me",
        "i want ",
        "i need "
    ]

    return any(phrase in message for phrase in order_phrases)


def get_reply(user_message):

    try:
        # Normal questions use only the shopping assistant.
        if not looks_like_order_request(user_message):
            return shopping_assistant(user_message)

        # Only likely order requests need Gemini order extraction.
        products = get_all_products()
        result = extract_order_items(user_message, products)

        if result["intent"] != "place_order":
            return shopping_assistant(user_message)

        if st.session_state.pending_order is not None:
            return (
                "You already have an order awaiting confirmation. "
                "Please confirm or cancel it below."
            )

        st.session_state.pending_order = build_order(
            result["items"],
            products
        )

        return "Got it! Please review your order summary below."

    except ValueError as error:
        return str(error)

    except Exception as error:
        print(f"Chat error: {error}")
        return (
            "I couldn't process that just now. "
            "Please try again in a moment."
        )

def customer_order_tracking():
    st.header("📦 Track My Order")
    st.write("Enter your Order ID and phone number to check your order.")

    with st.form("track_order_form"):
        order_number = st.text_input(
            "Order ID",
            placeholder="e.g. ORD-7AA04CFF"
        ).strip().upper()

        phone = st.text_input(
            "Phone Number",
            placeholder="Enter the phone number used at checkout"
        ).strip()

        submitted = st.form_submit_button(
            "Track Order",
            type="primary",
            use_container_width=True
        )

    if submitted:
        if not order_number or not phone:
            st.error("Please enter both your Order ID and phone number.")
            return

        details = get_order_details(order_number)

        if not details:
            st.error("Order not found. Please check your Order ID.")
            return

        order = details["order"]

        if order["phone"].strip() != phone:
            st.error("Phone number does not match this order.")
            return

        st.success("Order found!")

        st.subheader("Order Information")
        st.write(f"**Order ID:** {order['order_number']}")
        st.write(f"**Order Date:** {order['created_at']}")
        st.write(f"**Customer:** {order['name']}")
        st.write(f"**Status:** {order['status']}")
        st.write(f"**Total:** Rs. {order['total_amount']:,.2f}")
        st.write(
            f"**Delivery Address:** "
            f"{order.get('delivery_address') or 'Not provided'}"
        )

        st.subheader("Ordered Products")
        st.dataframe(
            details["items"],
            use_container_width=True,
            hide_index=True
        )

# ---------- Pages ----------


def customer_store():

    # ---------- CINEMATIC STORE HERO ----------


    st.markdown("## Explore Our Collection")
    st.caption("Discover products selected for your everyday technology needs.")

    products = get_all_products()

    if not products:
        st.info("Our shelves are empty right now. Please check back soon.")
        return

    # ---------- Search and filters ----------

    st.subheader("🔎 Search & Filters")

    col1, col2 = st.columns([2, 1])

    query = col1.text_input(
        "Search products",
        placeholder="Search by name, SKU, or description..."
    ).strip().lower()

    categories = sorted({
        p["category"]
        for p in products
        if p["category"]
    })

    selected_category = col2.selectbox(
        "Category",
        ["All Categories"] + categories
    )

    col3, col4, col5 = st.columns(3)

    prices = [float(p["price"]) for p in products]
    min_price = min(prices)
    max_price = max(prices)

    price_range = col3.slider(
        "Price range (Rs.)",
        min_value=min_price,
        max_value=max_price if max_price > min_price else min_price + 100,
        value=(min_price, max_price if max_price > min_price else min_price + 100),
        step=100.0
    )

    stock_filter = col4.selectbox(
        "Availability",
        ["All Products", "In Stock", "Out of Stock"]
    )

    sort_by = col5.selectbox(
        "Sort By",
        [
            "Default",
            "Price: Low to High",
            "Price: High to Low",
            "Name: A to Z"
        ]
    )

    # ---------- Apply filters ----------

    shown = []

    for product in products:

        searchable_text = (
            f"{product['name']} "
            f"{product['sku']} "
            f"{product['description'] or ''}"
        ).lower()

        if query and query not in searchable_text:
            continue

        if (
            selected_category != "All Categories"
            and product["category"] != selected_category
        ):
            continue

        if not (price_range[0] <= product["price"] <= price_range[1]):
            continue

        if stock_filter == "In Stock" and product["stock"] <= 0:
            continue

        if stock_filter == "Out of Stock" and product["stock"] > 0:
            continue

        shown.append(product)

    # ---------- Sorting ----------

    if sort_by == "Price: Low to High":
        shown.sort(key=lambda p: p["price"])

    elif sort_by == "Price: High to Low":
        shown.sort(key=lambda p: p["price"], reverse=True)

    elif sort_by == "Name: A to Z":
        shown.sort(key=lambda p: p["name"].lower())

    # ---------- Results ----------

    st.divider()

    st.write(f"**{len(shown)} product(s) found**")

    if not shown:
        st.warning("No products match your filters.")
        if st.button("Clear search and filters"):
            st.rerun()
        return

    columns = st.columns(3)

    for index, product in enumerate(shown):

        with columns[index % 3]:

            with st.container(border=True):
                
                display_product_image(product)

                st.subheader(product["name"])

                st.caption(f"SKU: {product['sku']}")

                st.write(product["description"] or "No description available.")

                st.markdown(
                    f"### Rs. {product['price']:,.2f}"
                )

                if product["stock"] <= 0:
                    st.error("Out of stock")

                elif product["stock"] <= 5:
                    st.warning(
                        f"Only {product['stock']} left!"
                    )

                else:
                    st.success("In stock")

                st.caption(
                    f"Category: {product['category']}"
                )

                quantity_key = f"cart_qty_{product['sku']}"
                st.session_state.setdefault(quantity_key, 1)
                st.session_state[quantity_key] = min(
                    max(1, int(st.session_state[quantity_key])),
                    max(1, int(product["stock"]))
                )

                qty_minus, qty_value, qty_plus = st.columns([1, 2, 1])

                if qty_minus.button(
                    "−",
                    key=f"store_minus_{product['sku']}",
                    disabled=product["stock"] <= 0 or st.session_state[quantity_key] <= 1,
                    use_container_width=True
                ):
                    st.session_state[quantity_key] -= 1
                    st.rerun()

                if qty_plus.button(
                    "+",
                    key=f"store_plus_{product['sku']}",
                    disabled=product["stock"] <= 0 or st.session_state[quantity_key] >= product["stock"],
                    use_container_width=True
                ):
                    st.session_state[quantity_key] += 1
                    st.rerun()

                qty_value.number_input(
                    "Quantity",
                    min_value=1,
                    max_value=max(1, int(product["stock"])),
                    step=1,
                    key=quantity_key,
                    disabled=product["stock"] <= 0
                )

                quantity = st.session_state[quantity_key]

                if st.button(
                    "🛒 Add to Cart",
                    key=f"add_cart_{product['sku']}",
                    use_container_width=True,
                    disabled=product["stock"] <= 0
                ):
                    success, message = add_to_cart(
                        product["sku"],
                        quantity
                    )

                    if success:
                        notify_and_rerun(message)
                    else:
                        st.error(message)


def shopping_cart():

    st.header("🛒 Your Shopping Cart")

    # Show the last successful checkout before checking whether the cart is empty.
    if st.session_state.get("last_order"):
        order = st.session_state.last_order
        st.success("🎉 Order placed successfully!")
        st.write(f"**Customer:** {order['customer_name']}")
        st.write(f"**Order ID:** {order['order_number']}")
        st.write(f"**Delivery Address:** {order.get('delivery_address', 'Not provided')}")
        st.write(f"**Total:** Rs. {order['total']:,.2f}")
        st.info("Order Status: Pending")

        if st.button("Start Shopping Again"):
            st.session_state.last_order = None
            st.rerun()
        return

    cart_items, total = get_cart_details()

    if not cart_items:
        st.info("Your shopping cart is empty.")
        return

    for item in cart_items:

        with st.container(border=True):

            col1, col2, col3 = st.columns([3, 2, 2])

            col1.write(f"**{item['name']}**")
            col1.caption(f"SKU: {item['sku']}")
            col1.write(f"Price: Rs. {item['price']:,.2f}")

            col2.write("**Quantity**")

            minus, quantity_display, plus = col2.columns([1, 1, 1])

            if minus.button("−", key=f"minus_{item['sku']}"):
                new_quantity = item["quantity"] - 1

                if new_quantity <= 0:
                    st.session_state.cart.pop(item["sku"], None)
                else:
                    st.session_state.cart[item["sku"]] = new_quantity

                st.rerun()

            quantity_display.write(
                f"**{item['quantity']}**"
            )

            if plus.button(
                "+",
                key=f"plus_{item['sku']}",
                disabled=item["quantity"] >= item["stock"]
            ):
                st.session_state.cart[item["sku"]] += 1
                st.rerun()

            col3.write("**Subtotal**")
            col3.write(f"Rs. {item['subtotal']:,.2f}")

            if col3.button(
                "Remove",
                key=f"remove_{item['sku']}"
            ):
                st.session_state.cart.pop(item["sku"], None)
                st.rerun()

    # Refresh total after quantity changes
    cart_items, total = get_cart_details()

    st.divider()

    st.markdown(f"## Total: Rs. {total:,.2f}")

    st.divider()

    st.subheader("📦 Checkout")

    with st.form("checkout_form"):

        customer_name = st.text_input("Full Name")

        phone = st.text_input("Phone Number")

        address = st.text_area("Delivery Address")

        st.markdown("### Order Summary")

        for item in cart_items:
            st.write(
                f"{item['name']} × {item['quantity']} "
                f"— Rs. {item['subtotal']:,.2f}"
            )

        st.markdown(f"### Total: Rs. {total:,.2f}")

        submitted = st.form_submit_button(
            "Place Order",
            type="primary",
            use_container_width=True
        )

        if submitted:

            if not customer_name.strip():
                st.error("Please enter your name.")

            elif not phone.strip():
                st.error("Please enter your phone number.")

            elif not address.strip():
                st.error("Please enter your delivery address.")

            else:
                try:
                    order_items = [
                        {
                            "sku": item["sku"],
                            "quantity": item["quantity"]
                        }
                        for item in cart_items
                    ]

                    order_number = create_order(
                        customer_name=customer_name.strip(),
                        phone=phone.strip(),
                        items=order_items,
                        delivery_address=address.strip()
                    )

                    st.session_state.cart = {}

                    st.session_state.last_order = {
                        "order_number": order_number,
                        "customer_name": customer_name.strip(),
                        "delivery_address": address.strip(),
                        "total": total
                    }

                    st.success("Your order has been placed successfully!")

                    st.rerun()

                except Exception as error:
                    st.error(f"Checkout failed: {error}")


def customer_chat():
    st.header("💬 Chat with our AI assistant")
    st.write("Ask about products or tell us what you would like to order.")

    if not st.session_state.messages:
        st.info('Try "What do you have in stock?" or "I want 2 of ..." with a product name.')

    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])

    user_message = st.chat_input("Ask about products or place an order...")

    if user_message:
        st.session_state.messages.append({"role": "user", "content": user_message})
        with st.chat_message("user"):
            st.markdown(user_message)
        with st.spinner("Checking that for you..."):
            add_reply(get_reply(user_message))
        st.rerun()

    if st.session_state.pending_order is not None:
        order_confirmation()


def order_confirmation():
    pending = st.session_state.pending_order

    with st.container(border=True):
        st.subheader("🧾 Your order summary")
        for line in pending["summary"]:
            st.write(line)
        st.markdown(f"### Total: Rs. {pending['total']:,.2f}")

        customer_name = st.text_input("Your name", key="web_customer_name")
        phone = st.text_input("Phone number", key="web_customer_phone")
        address = st.text_area("Delivery address", key="web_customer_address")
        col1, col2 = st.columns(2)

        if col1.button("Confirm order", type="primary", use_container_width=True):
            if not customer_name.strip() or not phone.strip() or not address.strip():
                st.error("Please enter your name, phone number, and delivery address.")
            else:
                try:
                    order_number = create_order(
                        customer_name=customer_name.strip(),
                        phone=phone.strip(),
                        items=pending["items"],
                        delivery_address=address.strip()
                    )
                    st.session_state.pending_order = None
                    add_reply(
                        "✅ Your order has been placed!\n\n"
                        f"**Order ID:** {order_number}\n\n"
                        f"**Total:** Rs. {pending['total']:,.2f}\n\n"
                        "**Status:** Pending"
                    )
                    st.rerun()
                except Exception as error:
                    st.error(f"Unable to create order: {error}")

        if col2.button("Cancel order", use_container_width=True):
            st.session_state.pending_order = None
            add_reply("Your pending order has been cancelled.")
            st.rerun()


def admin_dashboard():
    st.header("📊 Admin dashboard")
    products = get_all_products()
    orders = get_all_orders()

    total_sales = sum(o["total_amount"] for o in orders if o["status"] != "Cancelled")

    col1, col2, col3, col4, col5 = st.columns(5)
    col1.metric("Products", len(products))
    col2.metric("Orders", len(orders))
    col3.metric("Pending", sum(o["status"] == "Pending" for o in orders))
    col4.metric("Units in stock", sum(p["stock"] for p in products))
    col5.metric("Order value", f"Rs. {total_sales:,.0f}")
    st.caption("Order value leaves out cancelled orders.")

    orders_tab, inventory_tab,returns_tab = st.tabs(["Orders", "Inventory", "Return Requests"])

    with inventory_tab:
        low_stock = [p for p in products if p["stock"] <= 5]
        for product in low_stock:
            st.warning(f"{product['name']}: only {product['stock']} left")
        if products:
            if not low_stock:
                st.success("All products have sufficient stock.")

            st.subheader("Product Inventory Gallery")

            columns = st.columns(3)

            for index, product in enumerate(products):
                with columns[index % 3]:
                    with st.container(border=True):
                        display_product_image(product)

                        st.markdown(f"**{product['name']}**")
                        st.caption(f"SKU: {product['sku']}")
                        st.write(f"Price: Rs. {product['price']:,.2f}")
                        st.write(f"Stock: {product['stock']}")

            st.subheader("Inventory Data")
            st.dataframe(
                [dict(p) for p in products],
                use_container_width=True,
                hide_index=True
            )
        else:
            st.info("No products yet. Add one in Product Management.")

    with orders_tab:
        if not orders:
            st.info("No orders yet. They'll appear here once customers order.")
            return

        st.dataframe([dict(o) for o in orders], use_container_width=True, hide_index=True)

        selected = st.selectbox(
            "Search or select an order ID", [o["order_number"] for o in orders]
        )
        details = get_order_details(selected)
        if not details:
            return

        order = details["order"]
        col1, col2 = st.columns(2)
        col1.write(f"**Name:** {order['name']}")
        col2.write(f"**Phone:** {order['phone']}")
        col1.write(f"**Date:** {order['created_at']}")
        col2.write(f"**Total:** Rs. {order['total_amount']:,.2f}")
        st.write(f"**Delivery Address:** {order.get('delivery_address') or 'Not provided'}")
        st.dataframe(details["items"], use_container_width=True, hide_index=True)

        statuses = ["Pending", "Confirmed", "Processing",
                    "Shipped", "Delivered", "Cancelled"]
        new_status = st.selectbox(
            "Order status", statuses,
            index=statuses.index(order["status"]), key=f"status_{selected}"
        )

        if st.button("Update status", type="primary"):
            if new_status == order["status"]:
                st.info("The order already has this status.")
                return
            try:
                if update_order_status(selected, new_status):
                    notify_and_rerun("Order status updated")
                st.error("Could not update the order.")
            except Exception as error:
                st.error(str(error))


    # ============================================================
    # RETURN REQUEST MANAGEMENT
    # ============================================================

    with returns_tab:

        st.subheader("Customer Return Requests")

        return_requests = get_all_return_requests()

        if not return_requests:
            st.info("No return requests have been submitted yet.")

        else:

            # Summary metrics
            pending = [
                r for r in return_requests
                if r["status"] == "Pending"
            ]

            approved = [
                r for r in return_requests
                if r["status"] == "Approved"
            ]

            rejected = [
                r for r in return_requests
                if r["status"] == "Rejected"
            ]

            col1, col2, col3 = st.columns(3)

            col1.metric("Pending", len(pending))
            col2.metric("Approved", len(approved))
            col3.metric("Rejected", len(rejected))

            st.divider()

            st.subheader("All Return Requests")

            st.dataframe(
                return_requests,
                use_container_width=True,
                hide_index=True
            )

            st.divider()

            st.subheader("Review a Return Request")

            if not pending:
                st.success("There are no pending return requests.")

            else:

                selected_request = st.selectbox(
                    "Select pending request",
                    pending,
                    format_func=lambda r: (
                        f"Request #{r['id']} - "
                        f"{r['order_number']} - {r['name']}"
                    ),
                    key="selected_return_request"
                )

                st.write(
                    f"**Request ID:** {selected_request['id']}"
                )

                st.write(
                    f"**Order:** {selected_request['order_number']}"
                )

                st.write(
                    f"**Customer:** {selected_request['name']}"
                )

                st.write(
                    f"**Phone:** {selected_request['phone']}"
                )

                st.write(
                    f"**Order amount:** "
                    f"Rs. {selected_request['total_amount']:,.2f}"
                )

                st.write(
                    f"**Reason:** {selected_request['reason']}"
                )

                admin_note = st.text_area(
                    "Admin review note",
                    key=f"return_note_{selected_request['id']}",
                    placeholder="Enter your decision or explanation..."
                )

                col1, col2 = st.columns(2)

                with col1:
                    if st.button(
                        "Approve Return",
                        type="primary",
                        use_container_width=True
                    ):
                        try:
                            review_return_request(
                                selected_request["id"],
                                "Approved",
                                admin_note
                            )

                            notify_and_rerun(
                                "Return request approved successfully."
                            )

                        except Exception as error:
                            st.error(str(error))

                with col2:
                    if st.button(
                        "Reject Return",
                        use_container_width=True
                    ):
                        try:
                            review_return_request(
                                selected_request["id"],
                                "Rejected",
                                admin_note
                            )

                            notify_and_rerun(
                                "Return request rejected."
                            )

                        except Exception as error:
                            st.error(str(error))


def product_management():
    st.header("🛍️ Product management")
    tab1, tab2, tab3, tab4 = st.tabs(
        ["Add product", "Edit product", "Manage stock", "Delete product"]
    )
    products = get_all_products()
    names = {p["sku"]: f"{p['name']} ({p['sku']})" for p in products}

    def pick(key):
        return st.selectbox("Select product", list(names), format_func=names.get, key=key)

    with tab1:
        with st.form("add_product_form"):
            sku = st.text_input("Product SKU")
            name = st.text_input("Product name")
            description = st.text_area("Description")
            price = st.number_input("Price (Rs.)", min_value=0.0, step=100.0)
            stock = st.number_input("Initial stock", min_value=0, step=1)
            category = st.text_input("Category")

            if st.form_submit_button("Add product"):
                if not all([sku.strip(), name.strip(), category.strip()]):
                    st.error("SKU, name, and category are required.")
                else:
                    try:
                        if add_product(sku.strip(), name.strip(), description.strip(),
                                       price, stock, category.strip()):
                            notify_and_rerun("Product added")
                        st.error("Could not add product. Check whether the SKU already exists.")
                    except Exception as error:
                        st.error(str(error))

    if not products:
        for tab in (tab2, tab3, tab4):
            tab.info("No products yet. Add one first.")
        return

    with tab2:
        sku = pick("edit_sku")
        product = get_product_by_sku(sku)
        if product:
            with st.form(f"edit_form_{sku}"):
                name = st.text_input("Product name", value=product["name"])
                description = st.text_area("Description", value=product["description"] or "")
                price = st.number_input("Price (Rs.)", min_value=0.0,
                                        value=float(product["price"]), step=100.0)
                category = st.text_input("Category", value=product["category"] or "")

                if st.form_submit_button("Save changes"):
                    if not name.strip() or not category.strip():
                        st.error("Name and category are required.")
                    else:
                        try:
                            if update_product(sku, name.strip(), description.strip(),
                                              price, category.strip()):
                                notify_and_rerun("Changes saved")
                            st.error("Product not found.")
                        except Exception as error:
                            st.error(str(error))

    with tab3:
        sku = pick("stock_sku")
        product = get_product_by_sku(sku)
        if product:
            st.write("Current stock:", product["stock"])
            # Key includes the SKU so one product's number never carries to another
            new_stock = st.number_input("New stock quantity", min_value=0, step=1,
                                        value=int(product["stock"]), key=f"new_stock_{sku}")
            if st.button("Update stock"):
                try:
                    if update_stock(sku, new_stock):
                        notify_and_rerun("Stock updated")
                    st.error("Could not update stock.")
                except Exception as error:
                    st.error(str(error))

    with tab4:
        sku = pick("delete_sku")
        st.warning(f"You selected: {names[sku]}")
        confirmed = st.checkbox("I understand that this cannot be undone.",
                                key=f"confirm_{sku}")
        if st.button("Delete product", type="primary"):
            if not confirmed:
                st.error("Tick the box to confirm before deleting.")
            else:
                try:
                    success, message = delete_product(sku)
                    if success:
                        notify_and_rerun(message)
                    st.error(message)
                except Exception as error:
                    st.error(str(error))


# ---------- Navigation ----------

st.title("🛍️ AI Shopping Assistant")
st.caption("AI-powered eCommerce assistant for Shopify stores")

PAGES = {
    "Customer Store": customer_store,
    "Shopping Cart": shopping_cart,
    "AI Customer Chat": customer_chat,
    "Track My Order": customer_order_tracking,
    "Admin Dashboard": admin_dashboard,
    "Product Management": product_management,
}

PAGES[st.sidebar.radio("Navigation", list(PAGES))]()