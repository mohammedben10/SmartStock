from fastapi import FastAPI
from dataclasses import dataclass

app = FastAPI()

@dataclass
class Product:
    id: int
    name: str
    price: float

products:list[Product] = [
    Product(id=1, name="Product 1", price=10.0),
    Product(id=2, name="Product 2", price=20.0),
    Product(id=3, name="Product 3", price=30.0),
]  

def log_call(func):
    def wrapper():
        print("calling get_products")
        result = func()
        print("finished calling get_products")
        return result
    return wrapper

class DBConnectionSimulator:
    def __enter__(self):
        print("Opening database connection")
        return self
    def __exit__(self, exc_type, exc_value, traceback):
        print("Closing database connection")

@app.get("/products")
@log_call
def get_products():
    with DBConnectionSimulator():
        print("products from the list")
        return products

class ProductNotFoundError(Exception):
    pass

def get_product_by_id(product_id: int) -> Product:
    for product in products:
        if product.id == product_id:
            return product
    raise ProductNotFoundError(f"No product found with id {product_id}")

@app.get("/products/{product_id}")
def get_product(product_id: int):
    try:
        p = get_product_by_id(product_id)
        return p
    except ProductNotFoundError as e:
        return {"error": (e)}