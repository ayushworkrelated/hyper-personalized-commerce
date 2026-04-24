"""
Seed the product table with real Amazon products from Hugging Face.

Usage:
    cd backend
    python -m scripts.seed_amazon_data                       # defaults
    python -m scripts.seed_amazon_data --limit 500           # fewer rows
    python -m scripts.seed_amazon_data --subset raw_meta_Electronics
"""

import argparse
import hashlib
import sys
from pathlib import Path

# ── make `app` importable when run from backend/ ──
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from datasets import load_dataset  # noqa: E402
from sqlmodel import Session, SQLModel, select, text  # noqa: E402
from tqdm import tqdm  # noqa: E402

from app.database.session import engine  # noqa: E402
from app.models import Category, Product  # noqa: E402

DATASET_NAME = "McAuley-Lab/Amazon-Reviews-2023"
DEFAULT_SUBSET = "raw_meta_Electronics"
DEFAULT_LIMIT = 3000
BATCH_SIZE = 500


def _parse_price(raw) -> float:
    """Return a float price; fall back to 29.99."""
    if raw is None:
        return 29.99
    if isinstance(raw, (int, float)):
        return float(raw)
    try:
        cleaned = str(raw).replace("$", "").replace(",", "").strip()
        if not cleaned:
            return 29.99
        # handle range like "19.99 - 39.99" → take the first value
        val = float(cleaned.split("-")[0].split()[0])
        return val if val > 0 else 29.99
    except (ValueError, IndexError):
        return 29.99


def _is_valid_url(url) -> bool:
    """Return True if url is a non-empty string starting with http."""
    return bool(url) and isinstance(url, str) and url.startswith("http")


def _first_valid_url(lst) -> str | None:
    """Return the first valid URL from a list, or None."""
    if not lst or not isinstance(lst, list):
        return None
    for url in lst:
        if _is_valid_url(url):
            return url
    return None


def _pick_image(item: dict, title: str) -> str:
    """
    Select the best product image with priority:
      1. hi_res[0]  (if valid URL)
      2. large[0]   (if valid URL)
      3. thumb[0]   (if valid URL)
      4. picsum placeholder seeded by parent_asin or title hash
    """
    # ── Try top-level keys first (flat schema) ──
    for key in ("hi_res", "large", "thumb"):
        url = _first_valid_url(item.get(key))
        if url:
            return url

    # ── Try nested "images" list-of-dicts schema ──
    images = item.get("images")
    if images and isinstance(images, list):
        for key in ("hi_res", "large", "thumb"):
            for entry in images:
                if isinstance(entry, dict):
                    url = entry.get(key)
                    if _is_valid_url(url):
                        return url
                elif _is_valid_url(entry):
                    return entry

    # ── Fallback: deterministic picsum placeholder ──
    seed = item.get("parent_asin") or ""
    if not seed:
        seed = hashlib.md5(title.encode()).hexdigest()[:12]
    return f"https://picsum.photos/seed/{seed}/600/600"


def _build_description(item: dict) -> str:
    """Join description list into a single string."""
    desc = item.get("description")
    if not desc:
        return ""
    if isinstance(desc, list):
        return " ".join(str(d) for d in desc if d).strip()
    return str(desc).strip()


def _get_or_create_category(session: Session, name: str) -> int:
    """Return category id, creating it if it doesn't exist."""
    cat = session.exec(select(Category).where(Category.name == name)).first()
    if cat:
        return cat.id
    cat = Category(name=name, description=f"Amazon category: {name}")
    session.add(cat)
    session.flush()
    return cat.id


def main():
    parser = argparse.ArgumentParser(description="Seed DB with Amazon products")
    parser.add_argument("--subset", default=DEFAULT_SUBSET,
                        help=f"HF dataset subset (default: {DEFAULT_SUBSET})")
    parser.add_argument("--limit", type=int, default=DEFAULT_LIMIT,
                        help=f"Max products to import (default: {DEFAULT_LIMIT})")
    args = parser.parse_args()

    print(f"📦  Loading HuggingFace dataset: {DATASET_NAME} / {args.subset} ...")
    try:
        # Use the 'parquet' loader explicitly to bypass any repo scripts
        ds = load_dataset(
            "parquet",
            data_files=f"hf://datasets/{DATASET_NAME}/{args.subset}/*.parquet",
            split=f"train[:{args.limit}]",
        )
    except Exception as e:
        print(f"⚠️  Direct parquet loading failed: {e}. Falling back to default...")
        ds = load_dataset(
            DATASET_NAME,
            args.subset,
            split=f"full[:{args.limit}]",
            trust_remote_code=True,
        )
    print(f"✅  Loaded {len(ds)} items from dataset.\n")

    SQLModel.metadata.create_all(engine)

    with Session(engine) as session:
        # ── Truncate product table (cascade to events if needed) ──
        print("🗑️   Truncating product table …")
        session.exec(text("TRUNCATE TABLE product RESTART IDENTITY CASCADE"))
        session.commit()

        # ── Category cache ──
        cat_cache: dict[str, int] = {}

        products: list[Product] = []
        skipped = 0

        for idx, item in enumerate(tqdm(ds, desc="Preparing products", unit="item")):
            title = (item.get("title") or "").strip()
            if not title:
                skipped += 1
                continue

            # --- category ---
            cat_name = (item.get("main_category") or args.subset.replace("raw_meta_", "")).strip()
            if cat_name not in cat_cache:
                cat_cache[cat_name] = _get_or_create_category(session, cat_name)
            cat_id = cat_cache[cat_name]

            product = Product(
                title=title[:500],
                description=_build_description(item)[:2000],
                price=_parse_price(item.get("price")),
                image_url=_pick_image(item, title),
                category_id=cat_id,
            )
            products.append(product)

            # flush in batches
            if len(products) >= BATCH_SIZE:
                session.add_all(products)
                session.flush()
                products = []

        # remaining
        if products:
            session.add_all(products)
            session.flush()

        session.commit()
        total = idx + 1 - skipped  # noqa: F821
        print(f"\n🎉  Seeded {total} products ({skipped} skipped, "
              f"{len(cat_cache)} categories).")


if __name__ == "__main__":
    main()
