import os
from contextlib import contextmanager
from dotenv import load_dotenv
import psycopg
from psycopg.rows import dict_row

load_dotenv()

DB_CONFIG = (
    f"dbname={os.getenv('DB_NAME')} "
    f"user={os.getenv('DB_USER')} "
    f"password={os.getenv('DB_PASSWORD')} "
    f"host={os.getenv('DB_HOST')} "
    f"port={os.getenv('DB_PORT')}"
)

@contextmanager
def get_db_connection():
    """Context manager for PostgreSQL database connections using dictionary rows."""
    conn = psycopg.connect(DB_CONFIG, row_factory=dict_row)
    try:
        yield conn
    finally:
        conn.close()
