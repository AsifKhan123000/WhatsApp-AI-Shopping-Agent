# WhatsApp AI Shopping Assistant

An AI-powered shopping assistant that helps customers browse products, manage shopping carts, place orders, and track purchases through WhatsApp. It also includes a Streamlit dashboard for store and inventory management.

## Features

### WhatsApp Shopping Assistant
- Automated customer greetings.
- Product discovery and natural-language product requests.
- Add products to a shopping cart.
- View cart contents and order totals.
- Multi-step checkout process.
- Customer name and delivery address collection.
- Order confirmation and cancellation.
- Order tracking.
- Inventory availability validation.

### AI Integration
- Google Gemini integration for natural-language shopping assistance.
- AI-assisted product and order intent extraction.
- Retry handling for temporary API errors.
- Graceful handling of AI service failures.

### Order and Database Management
- SQLite database.
- Product and inventory management.
- Customer records.
- Order and order-item management.
- Automatic stock deduction after successful orders.
- Stock restoration when orders are cancelled.
- Duplicate message protection.
- Duplicate order prevention through checkout IDs.
- Interrupted checkout recovery.

### Store Dashboard
- Streamlit-based management interface.
- Product management.
- Inventory updates.
- Order management.
- Order status updates.

## Technology Stack

| Technology | Purpose |
|---|---|
| Python | Backend development |
| Streamlit | Store dashboard |
| Flask | WhatsApp webhook server |
| SQLite | Database |
| Google Gemini | AI integration |
| WhatsApp Cloud API | Messaging integration |
| Cloudflare Tunnel | Local webhook exposure |
| Requests | HTTP communication |

## Project Structure

```text
WhatsApp_AI_Agent/
│
├── app.py
├── webhook.py
├── chatbot.py
├── gemini.py
├── database.py
├── products.py
├── orders.py
├── whatsapp.py
├── whatsapp_orders.py
│
├── database/
│   └── store.db             # Generated automatically
│
├── data/
│
├── .streamlit/
│   └── config.toml
│
├── test_application_restart.py
├── test_checkout_cancellation.py
├── test_checkout_recovery.py
├── test_complete_shopping_journey.py
├── test_completed_checkout_recovery.py
├── test_crash_recovery.py
├── test_duplicate_webhook.py
├── test_invalid_checkout_recovery.py
├── test_order_ai.py
├── test_order_tracking.py
├── test_repeated_confirmation.py
├── test_stock_consistency.py
├── test_whatsapp.py
│
├── requirements.txt
├── .gitignore
└── README.md
```

## Installation

### 1. Clone the repository

```bash
git clone YOUR_GITHUB_REPOSITORY_URL
cd WhatsApp_AI_Agent
```

### 2. Create a virtual environment

Windows PowerShell:

```powershell
python -m venv venv
```

Activate it:

```powershell
.\venv\Scripts\Activate.ps1
```

### 3. Install dependencies

```powershell
pip install -r requirements.txt
```

### 4. Configure environment variables

Create a `.env` file in the project root:

```env
GEMINI_API_KEY=your_gemini_api_key
GEMINI_MODEL=gemini-3.8-flash

WHATSAPP_VERIFY_TOKEN=your_webhook_verify_token
WHATSAPP_APP_SECRET=your_meta_app_secret
WHATSAPP_ACCESS_TOKEN=your_whatsapp_access_token
WHATSAPP_PHONE_NUMBER_ID=your_phone_number_id
WHATSAPP_API_VERSION=v25.0
```

Replace the placeholder values with your own credentials.

**Security:** Never upload `.env` or expose API keys, access tokens, or application secrets in public repositories.

## Running the Application

The project has two main components.

### 1. Start the Streamlit Dashboard

```powershell
streamlit run app.py
```

### 2. Start the Flask Webhook Server

Open a separate terminal:

```powershell
python webhook.py
```

The Flask application runs locally on port 5000.

### 3. Expose the Webhook for WhatsApp Testing

Open another terminal:

```powershell
cloudflared tunnel --url http://localhost:5000
```

Use the generated HTTPS tunnel URL when configuring the Meta webhook callback.

The temporary Cloudflare URL may change when the tunnel restarts.

## Database

The application uses SQLite.

Database location:

```text
database/store.db
```

The database is initialized automatically through `init_db()`.

The application manages:
- Products
- Customers
- Orders
- Order items
- Customer conversations
- WhatsApp shopping sessions
- Processed message records

## Testing

The project includes regression tests for important business and application workflows.

**Latest regression testing result: 26/26 tests passed (100%).**

Verified areas include:

- Duplicate message prevention.
- Duplicate order prevention.
- Stock validation and consistency.
- Checkout cancellation.
- Invalid customer input handling.
- Order tracking.
- Customer session isolation.
- Database persistence.
- Interrupted checkout recovery.
- Repeated confirmation protection.
- WhatsApp delivery failure handling.
- Complete shopping journey.

Run an individual test using:

```powershell
python test_complete_shopping_journey.py
```

Other test scripts can be run individually in the same way.

## Security Considerations

- API credentials are stored in environment variables.
- `.env` is excluded through `.gitignore`.
- Local database files are excluded from Git.
- Duplicate webhook messages are handled through database-backed processing records.
- Order creation uses checkout identifiers to prevent duplicate orders.
- Webhook signature validation is implemented in the Flask integration.

## Current Project Status

The core shopping application, WhatsApp integration, database workflows, and regression testing have been implemented.

The latest regression test run completed successfully with 26 passing tests.

Production deployment, live business WhatsApp onboarding, and deployment-specific configuration remain separate steps.

## Future Improvements

- Production deployment.
- Persistent webhook hosting.
- Enhanced multilingual conversations.
- Advanced analytics and reporting.
- Additional automated integration testing.
- Improved monitoring and logging.

## License

Add your preferred open-source license before distributing the project.
