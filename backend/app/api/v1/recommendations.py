from fastapi import APIRouter, Depends, Query
from sqlalchemy import func
from sqlmodel import Session, select

from app.core.redis import get_cached_recommendations
from app.database.session import get_db
from app.models import Event, Product, ProductRead
from app.services.recommender import hybrid_recommend

router = APIRouter()


def _to_read(products: list[Product]) -> list[ProductRead]:
    results = []
    for p in products:
        data = ProductRead.model_validate(p)
        data.category_name = p.category.name if p.category else None
        results.append(data)
    return results


@router.get("/popular", response_model=list[ProductRead])
def popular_products(
    limit: int = Query(default=20, le=50),
    db: Session = Depends(get_db),
):
    """Top products by total view_item event count."""
    stmt = (
        select(Event.product_id, func.count(Event.id).label("cnt"))
        .where(Event.event_type == "view_item")
        .group_by(Event.product_id)
        .order_by(func.count(Event.id).desc())
        .limit(limit)
    )
    rows = db.exec(stmt).all()
    product_ids = [r[0] for r in rows]

    if not product_ids:
        products = db.exec(
            select(Product).order_by(Product.id.desc()).limit(limit)
        ).all()
    else:
        products = db.exec(
            select(Product).where(Product.id.in_(product_ids))
        ).all()
        order = {pid: idx for idx, pid in enumerate(product_ids)}
        products.sort(key=lambda p: order.get(p.id, 999))

    return _to_read(products)


@router.get("/session/{session_id}", response_model=list[ProductRead])
def session_recommendations(
    session_id: str,
    user_id: int | None = Query(default=None),
    limit: int = Query(default=20, le=50),
    db: Session = Depends(get_db),
):
    """Hybrid session-aware recommendations (collab + content-sim + popularity)."""
    products = hybrid_recommend(session_id, db, user_id=user_id, limit=limit)
    return _to_read(products)


@router.get("/{user_id}", response_model=list[ProductRead])
def user_recommendations(
    user_id: int,
    limit: int = Query(default=20, le=50),
    db: Session = Depends(get_db),
):
    """Personalized recommendations from Redis cache, falling back to popular."""
    cached = get_cached_recommendations(user_id)

    if cached:
        product_ids = cached[:limit]
        products = db.exec(
            select(Product).where(Product.id.in_(product_ids))
        ).all()
        order = {pid: idx for idx, pid in enumerate(product_ids)}
        products.sort(key=lambda p: order.get(p.id, 999))
    else:
        stmt = (
            select(Event.product_id, func.count(Event.id).label("cnt"))
            .where(Event.event_type == "view_item")
            .group_by(Event.product_id)
            .order_by(func.count(Event.id).desc())
            .limit(limit)
        )
        rows = db.exec(stmt).all()
        product_ids = [r[0] for r in rows]

        if not product_ids:
            products = db.exec(
                select(Product).order_by(Product.id.desc()).limit(limit)
            ).all()
        else:
            products = db.exec(
                select(Product).where(Product.id.in_(product_ids))
            ).all()
            order = {pid: idx for idx, pid in enumerate(product_ids)}
            products.sort(key=lambda p: order.get(p.id, 999))

    return _to_read(products)
