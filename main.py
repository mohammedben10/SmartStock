import os
import functools
from dotenv import load_dotenv
from pydantic import BaseModel
import psycopg
from psycopg import errors  # Used to catch specific PostgreSQL errors
from fastapi import FastAPI, HTTPException, status
import logging 

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

load_dotenv()

DB_CONFIG = (
    f"dbname={os.getenv('DB_NAME')} "
    f"user={os.getenv('DB_USER')} "
    f"password={os.getenv('DB_PASSWORD')} "
    f"host={os.getenv('DB_HOST')} "
    f"port={os.getenv('DB_PORT')}"
)

app = FastAPI()

def log_call(func):
    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        logger.info(f"calling {func.__name__}")
        result = func(*args, **kwargs)
        logger.info(f"finished calling {func.__name__}")
        return result
    return wrapper

class OrderItemInput(BaseModel):
    product_id: int
    quantity: int

class OrderInput(BaseModel):
    customer_id: int
    items: list[OrderItemInput]

@app.get("/products")
@log_call
def get_products():
    with psycopg.connect(DB_CONFIG) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM products;")
            return cur.fetchall()

@app.get("/products/{product_id}")
def get_product(product_id: int):
    with psycopg.connect(DB_CONFIG) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM products WHERE id = %s;", (product_id,))
            row = cur.fetchone()
            if row is None:
                raise HTTPException(status_code=404, detail=f"Product {product_id} not found")
            return row

@app.get("/orders/{order_id}")
def get_order_details(order_id: int):
    with psycopg.connect(DB_CONFIG) as conn:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT customers.name, products.name, order_items.quantity, products.price
                FROM order_items
                JOIN orders ON order_items.order_id = orders.id
                JOIN customers ON orders.customer_id = customers.id
                JOIN products ON order_items.product_id = products.id
                WHERE orders.id = %s;
            """, (order_id,))
            rows = cur.fetchall()
            if not rows:
                raise HTTPException(status_code=404, detail=f"Order {order_id} not found")
            return rows

@app.post("/orders", status_code=status.HTTP_201_CREATED)
def create_order(order: OrderInput):
    try:
        with psycopg.connect(DB_CONFIG) as conn:
            with conn.cursor() as cur:
                # 1. Insert order
                cur.execute(
                    "INSERT INTO orders (customer_id) VALUES (%s) RETURNING id;", 
                    (order.customer_id,)
                )
                order_id = cur.fetchone()[0]

                # 2. Insert line items
                for item in order.items:
                    cur.execute(
                        "INSERT INTO order_items (order_id, product_id, quantity) VALUES (%s, %s, %s);",
                        (order_id, item.product_id, item.quantity)
                    )

                conn.commit()
                return {"order_id": order_id}

    except errors.ForeignKeyViolation:
        # If customer_id or product_id doesn't exist in DB:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid customer_id or product_id: ID does not exist in database."
        )