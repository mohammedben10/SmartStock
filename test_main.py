from fastapi.testclient import TestClient
from main import app

client = TestClient(app)


def test_health_check():
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert data["database"] == "connected"


def test_get_products():
    response = client.get("/products")
    assert response.status_code == 200
    products = response.json()
    assert isinstance(products, list)
    if products:
        assert "id" in products[0]
        assert "name" in products[0]
        assert "price" in products[0]
        assert "quantity" in products[0]


def test_get_single_product_not_found():
    response = client.get("/products/999999")
    assert response.status_code == 404
    assert "not found" in response.json()["detail"].lower()


def test_get_low_stock_products():
    response = client.get("/products/low-stock?threshold=5")
    assert response.status_code == 200
    items = response.json()
    assert isinstance(items, list)
    for item in items:
        assert item["current_stock"] <= 5


def test_create_order_invalid_product():
    response = client.post(
        "/orders",
        json={"customer_id": 1, "items": [{"product_id": 999999, "quantity": 1}]},
    )
    assert response.status_code == 400
    assert "does not exist" in response.json()["detail"].lower()


def test_create_order_invalid_customer():
    response = client.post(
        "/orders",
        json={"customer_id": 999999, "items": [{"product_id": 2, "quantity": 1}]},
    )
    assert response.status_code == 400
    assert "customer with id 999999 does not exist" in response.json()["detail"].lower()


def test_create_order_insufficient_stock():
    # Attempting to order an absurdly large quantity
    response = client.post(
        "/orders",
        json={"customer_id": 1, "items": [{"product_id": 2, "quantity": 9999999}]},
    )
    assert response.status_code == 400
    assert "insufficient stock" in response.json()["detail"].lower()


def test_create_order_successful_stock_deduction():
    # 1. Create a dedicated product with known stock
    prod_res = client.post(
        "/products",
        json={"name": "Test Wireless Mouse", "price": 25.50, "quantity": 10},
    )
    assert prod_res.status_code == 201
    product = prod_res.json()
    product_id = product["id"]
    initial_stock = product["quantity"]

    # 2. Place an order for 3 units
    order_res = client.post(
        "/orders",
        json={"customer_id": 1, "items": [{"product_id": product_id, "quantity": 3}]},
    )
    assert order_res.status_code == 201
    order_data = order_res.json()
    assert "order_id" in order_data
    assert order_data["status"] == "success"

    # 3. Verify stock has decreased from 10 to 7
    updated_prod_res = client.get(f"/products/{product_id}")
    assert updated_prod_res.status_code == 200
    assert updated_prod_res.json()["quantity"] == initial_stock - 3

    # 4. Verify order details endpoint
    order_detail_res = client.get(f"/orders/{order_data['order_id']}")
    assert order_detail_res.status_code == 200
    details = order_detail_res.json()
    assert details["order_id"] == order_data["order_id"]
    assert len(details["items"]) == 1
    assert details["items"][0]["quantity"] == 3
    assert float(details["items"][0]["subtotal"]) == 76.50


def test_get_top_selling_analytics():
    response = client.get("/analytics/top-selling?limit=3")
    assert response.status_code == 200
    top_products = response.json()
    assert isinstance(top_products, list)
    if top_products:
        assert "total_units_sold" in top_products[0]
        assert "total_revenue" in top_products[0]


def test_get_inventory_summary_analytics():
    response = client.get("/analytics/summary")
    assert response.status_code == 200
    summary = response.json()
    assert "total_products" in summary
    assert "low_stock_products_count" in summary
    assert "total_orders_placed" in summary
    assert "total_revenue" in summary
    assert summary["total_products"] > 0