from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session, select

from app.database.session import get_db
from app.models import Product, ProductCreate, ProductRead

router = APIRouter()


@router.get("", response_model=list[ProductRead])
def list_products(
    skip: int = 0,
    limit: int = 50,
    db: Session = Depends(get_db),
):
    products = db.exec(select(Product).offset(skip).limit(limit)).all()
    results = []
    for p in products:
        data = ProductRead.model_validate(p)
        data.category_name = p.category.name if p.category else None
        results.append(data)
    return results


@router.get("/{product_id}", response_model=ProductRead)
def get_product(product_id: int, db: Session = Depends(get_db)):
    product = db.get(Product, product_id)
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    data = ProductRead.model_validate(product)
    data.category_name = product.category.name if product.category else None
    return data


@router.post("", response_model=ProductRead, status_code=201)
def create_product(payload: ProductCreate, db: Session = Depends(get_db)):
    product = Product.model_validate(payload)
    db.add(product)
    db.commit()
    db.refresh(product)
    data = ProductRead.model_validate(product)
    data.category_name = product.category.name if product.category else None
    return data
