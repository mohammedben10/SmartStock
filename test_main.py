from fastapi.testclient import TestClient
from main import app

client = TestClient(app)

def test_get_products():
    response = client.get("/products")
    assert response.status_code == 200

def test_get_single_product_not_found():
    response = client.get("/products/999999")
    assert response.status_code == 404

def test_create_order_invalid_product():
    response = client.post("/orders", json={
        "customer_id": 1,
        "items": [{"product_id": 999999, "quantity": 1}]
    })
    assert response.status_code == 400