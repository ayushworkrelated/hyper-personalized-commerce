"""Embed all product title+description using sentence-transformers and store in DB.

Includes the category name in the embedding text so that products in the
same category cluster together, rather than being misled by shared adjectives.

Usage (from backend/):
    python -m scripts.embed_products
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlmodel import Session, select  # noqa: E402

from app.core.embeddings import get_embeddings  # noqa: E402
from app.database.session import engine  # noqa: E402
from app.models import Product  # noqa: E402


def embed_all():
    with Session(engine) as db:
        products = db.exec(select(Product)).all()
        if not products:
            print("No products found — run the seed script first.")
            return

        # Include category name so embeddings have strong category signal
        # e.g. "Home & Kitchen: Wireless Ceramic Mug Set. High-quality ceramic mug set..."
        texts = []
        for p in products:
            cat = p.category.name if p.category else "General"
            texts.append(f"{cat}: {p.title}. {p.description}")

        print(f"Encoding {len(texts)} products with all-MiniLM-L6-v2 …")
        for i, t in enumerate(texts[:3]):
            print(f"  Sample [{i}]: {t[:80]}…")

        vectors = get_embeddings(texts)

        for product, vec in zip(products, vectors):
            product.embedding = vec
            db.add(product)

        db.commit()
        print(f"Embedded {len(products)} products ✓")


if __name__ == "__main__":
    embed_all()
