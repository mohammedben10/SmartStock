import functools
import logging
from pathlib import Path
from typing import List
from decimal import Decimal
from fastapi import FastAPI, HTTPException, Query, status
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from psycopg import errors

from database import get_db_connection
from models import (
    CustomerResponse,
    InventorySummary,
    LowStockProduct,
    OrderDetailResponse,
    OrderInput,
    OrderItemDetail,
    ProductCreate,
    ProductResponse,
    TopSellingProduct,
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

STATIC_DIR = Path(__file__).resolve().parent / "static"

app = FastAPI(
    title="SmartStock API",
    version="0.2.0",
    description="A robust inventory & sales order management API built with FastAPI and PostgreSQL.",
)

if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.get("/", include_in_schema=False)
def serve_console():
    """Serve the SmartStock browser console (inventory, orders, analytics)."""
    index_file = STATIC_DIR / "index.html"
    if index_file.exists():
        return FileResponse(str(index_file))
    return {"service": "SmartStock API", "docs": "/docs", "health": "/health"}


def log_call(func):
    """Decorator to log start and end of function execution."""
    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        logger.info(f"calling {func.__name__}")
        result = func(*args, **kwargs)
        logger.info(f"finished calling {func.__name__}")
        return result
    return wrapper


@app.get("/health", tags=["Health"])
def health_check():
    """Health check endpoint verifying application and database connectivity."""
    try:
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT 1;")
        return {"status": "healthy", "database": "connected"}
    except Exception as e:
        logger.error(f"Health check failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database connection unavailable",
        )


# ==========================================
# CUSTOMERS ENDPOINTS
# ==========================================

@app.get("/customers", response_model=List[CustomerResponse], tags=["Customers"])
def get_customers():
    """Retrieve all registered customers (used by the console order form)."""
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT id, name, email FROM customers ORDER BY id ASC;")
            return cur.fetchall()


# ==========================================
# PRODUCTS ENDPOINTS
# ==========================================

@app.get("/products", response_model=List[ProductResponse], tags=["Products"])
@log_call
def get_products():
    """Retrieve all products in the catalog with real-time stock levels."""
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT id, name, price, quantity FROM products ORDER BY id ASC;")
            return cur.fetchall()


@app.get("/products/low-stock", response_model=List[LowStockProduct], tags=["Products"])
def get_low_stock_products(threshold: int = Query(default=10, ge=0, description="Stock alert threshold")):
    """Retrieve all products with quantity less than or equal to the threshold."""
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id, name, price, quantity AS current_stock
                FROM products
                WHERE quantity <= %s
                ORDER BY quantity ASC;
                """,
                (threshold,),
            )
            return cur.fetchall()


@app.get("/products/{product_id}", response_model=ProductResponse, tags=["Products"])
def get_product(product_id: int):
    """Retrieve a single product by its ID."""
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id, name, price, quantity FROM products WHERE id = %s;",
                (product_id,),
            )
            row = cur.fetchone()
            if row is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Product {product_id} not found",
                )
            return row


@app.post("/products", response_model=ProductResponse, status_code=status.HTTP_201_CREATED, tags=["Products"])
def create_product(product: ProductCreate):
    """Add a new product to the catalog."""
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO products (name, price, quantity)
                VALUES (%s, %s, %s)
                RETURNING id, name, price, quantity;
                """,
                (product.name, product.price, product.quantity),
            )
            created_product = cur.fetchone()
            conn.commit()
            return created_product


# ==========================================
# ORDERS ENDPOINTS
# ==========================================

@app.get("/orders/{order_id}", response_model=OrderDetailResponse, tags=["Orders"])
def get_order_details(order_id: int):
    """Retrieve full details of an order, including customer info and line items with subtotals."""
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            # 1. Fetch order header and customer
            cur.execute(
                """
                SELECT o.id AS order_id, c.name AS customer_name, c.email AS customer_email
                FROM orders o
                JOIN customers c ON o.customer_id = c.id
                WHERE o.id = %s;
                """,
                (order_id,),
            )
            order_header = cur.fetchone()
            if not order_header:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Order {order_id} not found",
                )

            # 2. Fetch line items
            cur.execute(
                """
                SELECT 
                    p.id AS product_id,
                    p.name AS product_name,
                    oi.quantity,
                    p.price AS unit_price,
                    (oi.quantity * p.price) AS subtotal
                FROM order_items oi
                JOIN products p ON oi.product_id = p.id
                WHERE oi.order_id = %s;
                """,
                (order_id,),
            )
            items_raw = cur.fetchall()

            items = [
                OrderItemDetail(
                    product_id=row["product_id"],
                    product_name=row["product_name"],
                    quantity=row["quantity"],
                    unit_price=row["unit_price"],
                    subtotal=row["subtotal"],
                )
                for row in items_raw
            ]

            total_amount = sum((item.subtotal for item in items), Decimal("0.00"))

            return OrderDetailResponse(
                order_id=order_header["order_id"],
                customer_name=order_header["customer_name"],
                customer_email=order_header["customer_email"],
                items=items,
                total_amount=total_amount,
            )


@app.post("/orders", status_code=status.HTTP_201_CREATED, tags=["Orders"])
def create_order(order: OrderInput):
    """
    Create an order with transactional stock validation.
    Verifies customer existence and atomically deducts inventory for each item.
    """
    if not order.items:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Order must contain at least one item.",
        )

    try:
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                # 1. Verify customer exists
                cur.execute("SELECT id FROM customers WHERE id = %s;", (order.customer_id,))
                if not cur.fetchone():
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail=f"Customer with ID {order.customer_id} does not exist.",
                    )

                # 2. Check and lock products for inventory validation (FOR UPDATE prevents race conditions)
                for item in order.items:
                    cur.execute(
                        "SELECT id, name, quantity FROM products WHERE id = %s FOR UPDATE;",
                        (item.product_id,),
                    )
                    product = cur.fetchone()
                    if not product:
                        raise HTTPException(
                            status_code=status.HTTP_400_BAD_REQUEST,
                            detail=f"Product with ID {item.product_id} does not exist.",
                        )
                    if product["quantity"] < item.quantity:
                        raise HTTPException(
                            status_code=status.HTTP_400_BAD_REQUEST,
                            detail=(
                                f"Insufficient stock for '{product['name']}'. "
                                f"Available: {product['quantity']}, Requested: {item.quantity}."
                            ),
                        )

                # 3. Create order
                cur.execute(
                    "INSERT INTO orders (customer_id) VALUES (%s) RETURNING id;",
                    (order.customer_id,),
                )
                order_id = cur.fetchone()["id"]

                # 4. Insert line items & decrement stock
                for item in order.items:
                    cur.execute(
                        "INSERT INTO order_items (order_id, product_id, quantity) VALUES (%s, %s, %s);",
                        (order_id, item.product_id, item.quantity),
                    )
                    cur.execute(
                        "UPDATE products SET quantity = quantity - %s WHERE id = %s;",
                        (item.quantity, item.product_id),
                    )

                conn.commit()
                return {
                    "order_id": order_id,
                    "status": "success",
                    "message": "Order created and stock successfully updated.",
                }

    except HTTPException:
        raise
    except errors.ForeignKeyViolation:
        logger.error(f"ForeignKeyViolation when creating order: {order}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid customer_id or product_id.",
        )
    except Exception as e:
        logger.error(f"Unexpected error creating order: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to process order.",
        )


# ==========================================
# ANALYTICS ENDPOINTS
# ==========================================

@app.get("/analytics/top-selling", response_model=List[TopSellingProduct], tags=["Analytics"])
def get_top_selling_products(limit: int = Query(default=5, ge=1, le=50)):
    """Retrieve top-selling products ranked by total units sold and revenue."""
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT 
                    p.id AS product_id,
                    p.name AS product_name,
                    COALESCE(SUM(oi.quantity), 0)::INTEGER AS total_units_sold,
                    COALESCE(SUM(oi.quantity * p.price), 0)::NUMERIC(12, 2) AS total_revenue
                FROM products p
                JOIN order_items oi ON oi.product_id = p.id
                GROUP BY p.id, p.name
                ORDER BY total_units_sold DESC
                LIMIT %s;
                """,
                (limit,),
            )
            return cur.fetchall()


@app.get("/analytics/summary", response_model=InventorySummary, tags=["Analytics"])
def get_inventory_summary(low_stock_threshold: int = Query(default=5, ge=0)):
    """Retrieve high-level inventory and sales business metrics."""
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            # Total products & low stock count
            cur.execute(
                """
                SELECT 
                    COUNT(*)::INTEGER AS total_products,
                    COUNT(*) FILTER (WHERE quantity <= %s)::INTEGER AS low_stock_count
                FROM products;
                """,
                (low_stock_threshold,),
            )
            prod_stats = cur.fetchone()

            # Total orders & total revenue
            cur.execute(
                """
                SELECT 
                    COUNT(DISTINCT o.id)::INTEGER AS total_orders,
                    COALESCE(SUM(oi.quantity * p.price), 0)::NUMERIC(12, 2) AS total_revenue
                FROM orders o
                LEFT JOIN order_items oi ON o.id = oi.order_id
                LEFT JOIN products p ON oi.product_id = p.id;
                """
            )
            sales_stats = cur.fetchone()

            return InventorySummary(
                total_products=prod_stats["total_products"],
                low_stock_products_count=prod_stats["low_stock_count"],
                total_orders_placed=sales_stats["total_orders"],
                total_revenue=sales_stats["total_revenue"],
            )