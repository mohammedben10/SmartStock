from decimal import Decimal
from typing import List, Optional
from pydantic import BaseModel, Field


# --- Product Schemas ---
class ProductBase(BaseModel):
    name: str = Field(..., examples=["Laptop"])
    price: Decimal = Field(..., gt=0, examples=[Decimal("999.99")])
    quantity: int = Field(..., ge=0, examples=[25])


class ProductCreate(ProductBase):
    pass


class ProductResponse(ProductBase):
    id: int


# --- Order Schemas ---
class OrderItemInput(BaseModel):
    product_id: int
    quantity: int = Field(..., gt=0, examples=[2])


class OrderInput(BaseModel):
    customer_id: int
    items: List[OrderItemInput]


class OrderItemDetail(BaseModel):
    product_id: int
    product_name: str
    quantity: int
    unit_price: Decimal
    subtotal: Decimal


class OrderDetailResponse(BaseModel):
    order_id: int
    customer_name: str
    customer_email: Optional[str] = None
    items: List[OrderItemDetail]
    total_amount: Decimal


# --- Analytics Schemas ---
class LowStockProduct(BaseModel):
    id: int
    name: str
    price: Decimal
    current_stock: int


class TopSellingProduct(BaseModel):
    product_id: int
    product_name: str
    total_units_sold: int
    total_revenue: Decimal


class InventorySummary(BaseModel):
    total_products: int
    low_stock_products_count: int
    total_orders_placed: int
    total_revenue: Decimal


# --- Customer Schemas ---
class CustomerResponse(BaseModel):
    id: int
    name: str
    email: str
