from datetime import datetime

from pgvector.sqlalchemy import Vector
from sqlalchemy import Column, JSON
from sqlmodel import Field, Relationship, SQLModel


class Category(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    name: str = Field(index=True, unique=True)
    description: str = ""

    products: list["Product"] = Relationship(back_populates="category")


class Product(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    title: str = Field(index=True)
    description: str = ""
    price: float = Field(ge=0)
    image_url: str = ""
    category_id: int | None = Field(default=None, foreign_key="category.id")
    created_at: datetime = Field(default_factory=datetime.utcnow)
    embedding: list[float] | None = Field(
        default=None, sa_column=Column(Vector(384), nullable=True)
    )

    category: Category | None = Relationship(back_populates="products")


class User(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    email: str = Field(index=True, unique=True)
    username: str = Field(index=True, unique=True)
    hashed_password: str
    is_admin: bool = Field(default=False)
    created_at: datetime = Field(default_factory=datetime.utcnow)


# ── Read schemas (avoid exposing hashed_password) ──


class UserRead(SQLModel):
    id: int
    email: str
    username: str
    is_admin: bool


class UserCreate(SQLModel):
    email: str
    username: str
    password: str


class ProductRead(SQLModel):
    id: int
    title: str
    description: str
    price: float
    image_url: str
    category_id: int | None
    category_name: str | None = None


class ProductCreate(SQLModel):
    title: str
    description: str
    price: float
    image_url: str = ""
    category_id: int | None = None


# ── Event tracking ──


class Event(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    session_id: str = Field(index=True)
    user_id: int | None = Field(default=None, index=True)
    event_type: str = Field(index=True)  # view_item, click_item, add_to_cart
    product_id: int = Field(foreign_key="product.id", index=True)
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    metadata_: dict = Field(default_factory=dict, sa_type=JSON)


class EventCreate(SQLModel):
    session_id: str
    user_id: int | None = None
    event_type: str
    product_id: int
    timestamp: datetime | None = None
    metadata_: dict | None = None


class EventRead(SQLModel):
    id: int
    session_id: str
    user_id: int | None
    event_type: str
    product_id: int
    timestamp: datetime
    metadata_: dict
