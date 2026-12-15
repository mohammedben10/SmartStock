# SmartStock API

[![Python](https://img.shields.io/badge/Python-3.10%2B-blue.svg?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.110%2B-009688.svg?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-15%2B-336791.svg?logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![Tests](https://img.shields.io/badge/Tests-10%20Passed-success.svg?logo=pytest&logoColor=white)](https://docs.pytest.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

A robust, production-ready inventory and sales order management REST API built with **FastAPI** and **PostgreSQL**, shipped with a dark web console for warehouse operators. Designed with strict data integrity, row-level transaction safety to eliminate race conditions, and real-time inventory analytics.

---

## Key Features

* **Dark Web Console (`/`)**: A dependency-free operations dashboard served by the API itself - KPI cards, searchable inventory table, low-stock alerts, top-selling bars, and forms to add products and place orders.
* **Real-Time Catalog Management**: Full CRUD operations with automatic stock tracking and structured JSON responses.
* **Transactional Stock Allocation**:
  * Atomically validates and deducts inventory on order placement.
  * Uses PostgreSQL row-level locks (`SELECT ... FOR UPDATE`) to prevent race conditions and overselling.
  * Rejects orders with a detailed `400 Bad Request` if requested stock exceeds availability.
* **Proactive Inventory Monitoring**: `GET /products/low-stock` endpoint to alert warehouse operators before products stock out.
* **Sales & Revenue Analytics**:
  * `GET /analytics/top-selling` - aggregates top-performing products ranked by sales volume and generated revenue.
  * `GET /analytics/summary` - executive KPI snapshot (total products, low-stock count, order count, lifetime revenue).
* **Strict Schema Validation**: Powered by Pydantic v2 request/response models with typed validation.
* **Automated Test Suite**: 10 integration and unit tests covering health checks, error cases, stock deduction, and analytics.

---

## System Architecture

```mermaid
flowchart TD
    Client["Web Console (/) / Swagger UI / API Client"]

    subgraph FastAPI App
        Router["FastAPI Application (main.py)"]
        Validation["Pydantic v2 Schemas (models.py)"]
        Decorator["Logging & Execution Decorators"]
        DBManager["Connection Manager & dict_row (database.py)"]
    end

    subgraph PostgreSQL Database
        T_Customers[("customers")]
        T_Products[("products")]
        T_Orders[("orders")]
        T_OrderItems[("order_items")]
    end

    Client -->|HTTP REST Requests| Router
    Router --> Validation
    Router --> Decorator
    Router --> DBManager
    DBManager -->|Transactions & Row-Level Locks| PostgreSQL Database
```

---

## Project Structure

```text
smartstock/
|-- database.py           # Database connection manager with psycopg dict_row factory
|-- models.py             # Pydantic v2 schemas for request validation & API responses
|-- main.py               # FastAPI application, route handlers, and error mapping
|-- static/
|   `-- index.html        # Operations console (KPIs, inventory, orders, analytics)
|-- schema.sql            # PostgreSQL DDL schema with foreign keys and indexes
|-- scripts/
|   `-- seed_data.py      # Seed script with realistic sample products and customers
|-- test_main.py          # Pytest suite with 10 integration and unit tests
|-- .env.example          # Template for database configuration credentials
|-- pyproject.toml        # Project dependencies and packaging configuration
|-- LICENSE               # MIT License
`-- README.md             # Project documentation and API showcase
```

---

## Quickstart

### 1. Prerequisites

* Python 3.10+
* PostgreSQL 15+ running locally or in Docker

### 2. Clone & Create a Virtual Environment

```bash
git clone https://github.com/mohammedben10/SmartStock.git
cd SmartStock

python -m venv .venv
# Windows:
.venv\Scripts\activate
# Linux / macOS:
source .venv/bin/activate
```

### 3. Install Dependencies

```bash
pip install -e ".[dev]"
```

### 4. Configure Environment Variables

```bash
cp .env.example .env
```

Edit `.env` with your PostgreSQL settings:

```ini
DB_NAME=smartstock
DB_USER=postgres
DB_PASSWORD=your_postgres_password
DB_HOST=localhost
DB_PORT=5432
```

### 5. Initialize Database & Seed Sample Data

```bash
psql -U postgres -d smartstock -f schema.sql
python scripts/seed_data.py
```

### 6. Run the Application

```bash
uvicorn main:app --reload
```

* **Operations console**: http://127.0.0.1:8000/
* **Interactive Swagger UI**: http://127.0.0.1:8000/docs
* **ReDoc**: http://127.0.0.1:8000/redoc

---

## API Endpoints

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/` | Operations console (HTML) |
| `GET` | `/health` | Health check verifying database connectivity |
| `GET` | `/customers` | List customers available for orders |
| `GET` | `/products` | List all products with current stock and prices |
| `GET` | `/products/low-stock?threshold=10` | Filter items at or below the stock threshold |
| `GET` | `/products/{product_id}` | Retrieve details of a specific product |
| `POST` | `/products` | Add a new product to inventory |
| `POST` | `/orders` | Place an order (validates and deducts stock atomically) |
| `GET` | `/orders/{order_id}` | Retrieve order details, line items, and calculated totals |
| `GET` | `/analytics/top-selling?limit=5` | Top-selling products by units sold and revenue |
| `GET` | `/analytics/summary` | High-level inventory & sales metrics |

---

## Example API Usage

### Place an Order (`POST /orders`)

```bash
curl -X POST "http://127.0.0.1:8000/orders" \
  -H "Content-Type: application/json" \
  -d '{
    "customer_id": 1,
    "items": [
      {"product_id": 2, "quantity": 3}
    ]
  }'
```

**Response (201 Created):**

```json
{
  "order_id": 5010,
  "status": "success",
  "message": "Order created and stock successfully updated."
}
```

### Insufficient Stock (`POST /orders`)

If an order requests more stock than available, the transaction is rolled back and nothing is deducted:

```json
{
  "detail": "Insufficient stock for 'Wireless Noise-Canceling Headphones'. Available: 2, Requested: 5."
}
```

### Top-Selling Analytics (`GET /analytics/top-selling?limit=3`)

```json
[
  {
    "product_id": 2,
    "product_name": "Mechanical Keyboard",
    "total_units_sold": 45,
    "total_revenue": "4027.50"
  },
  {
    "product_id": 5,
    "product_name": "USB-C Multiport Hub",
    "total_units_sold": 38,
    "total_revenue": "1330.00"
  }
]
```

---

## Running Tests

The integration tests expect a running PostgreSQL database configured through `.env` as above.

```bash
pytest -v
```

All 10 tests cover the happy paths, database constraints, insufficient stock rejection, and analytical calculations.

---

## License

This project is licensed under the [MIT License](LICENSE).
