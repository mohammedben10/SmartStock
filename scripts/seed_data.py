"""Seed database with realistic initial inventory and customers."""
import sys
from pathlib import Path

# Ensure root directory is in sys.path
sys.path.append(str(Path(__file__).parent.parent))

from database import get_db_connection

SAMPLE_CUSTOMERS = [
    ("Mohammed Ben", "mohammed@example.com"),
    ("Sarah Connor", "sarah@example.com"),
    ("Alex Rivera", "alex.rivera@example.com"),
    ("Elena Rostova", "elena@example.com"),
]

SAMPLE_PRODUCTS = [
    ("Ergonomic Office Chair", 199.99, 15),
    ("Mechanical Keyboard", 89.50, 42),
    ("27-inch 4K Monitor", 349.00, 8),
    ("Wireless Noise-Canceling Headphones", 129.99, 5),     # Low stock
    ("USB-C Multiport Hub", 35.00, 60),
    ("Standing Desk Mat", 45.00, 3),                        # Low stock
    ("Ultra-Fast NVMe SSD 1TB", 110.00, 22),
    ("HD Webcam 1080p", 49.99, 0),                          # Out of stock
    ("Laptop Aluminum Stand", 29.99, 18),
    ("Desk LED Light Bar", 39.50, 2),                       # Low stock
]


def seed_database():
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            print("Seeding customers...")
            for name, email in SAMPLE_CUSTOMERS:
                cur.execute(
                    """
                    INSERT INTO customers (name, email)
                    VALUES (%s, %s)
                    ON CONFLICT (email) DO NOTHING;
                    """,
                    (name, email),
                )

            print("Seeding products...")
            for name, price, qty in SAMPLE_PRODUCTS:
                cur.execute(
                    """
                    INSERT INTO products (name, price, quantity)
                    VALUES (%s, %s, %s)
                    ON CONFLICT DO NOTHING;
                    """,
                    (name, price, qty),
                )

            conn.commit()
            print("Database successfully seeded!")


if __name__ == "__main__":
    seed_database()
