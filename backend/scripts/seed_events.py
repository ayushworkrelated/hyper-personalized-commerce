"""
Seed fake user events so collaborative filtering has data to train on.

Creates 5 users and ~200 events with varying preferences per user.
Usage (from backend/):
    python -m scripts.seed_events
"""

import random
import sys
from datetime import datetime, timedelta
from hashlib import sha256
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlmodel import Session, SQLModel, select  # noqa: E402

from app.database.session import engine  # noqa: E402
from app.models import Category, Event, Product, User  # noqa: E402

USERS = [
    ("alice@example.com", "alice", "pass123"),
    ("bob@example.com", "bob", "pass123"),
    ("carol@example.com", "carol", "pass123"),
    ("dave@example.com", "dave", "pass123"),
    ("eve@example.com", "eve", "pass123"),
]

EVENT_TYPES = ["view_item", "click_item", "add_to_cart"]


def seed_events():
    SQLModel.metadata.create_all(engine)

    with Session(engine) as db:
        # ── Ensure users exist ──
        user_ids = []
        for email, username, password in USERS:
            existing = db.exec(select(User).where(User.email == email)).first()
            if existing:
                user_ids.append(existing.id)
                continue
            u = User(
                email=email,
                username=username,
                hashed_password=sha256(password.encode()).hexdigest(),
            )
            db.add(u)
            db.flush()
            user_ids.append(u.id)

        # ── Get product ids grouped by category ──
        categories = db.exec(select(Category)).all()
        cat_products: dict[str, list[int]] = {}
        for cat in categories:
            pids = [
                p.id
                for p in db.exec(
                    select(Product).where(Product.category_id == cat.id)
                ).all()
            ]
            cat_products[cat.name] = pids

        cat_names = list(cat_products.keys())
        if not cat_names:
            print("No categories/products found — run app.seed first.")
            return

        # ── Each user prefers 1-2 categories more heavily ──
        user_prefs = {}
        for uid in user_ids:
            favs = random.sample(cat_names, k=min(2, len(cat_names)))
            user_prefs[uid] = favs

        # ── Generate events ──
        now = datetime.utcnow()
        event_count = 0
        for uid in user_ids:
            fav_cats = user_prefs[uid]
            fav_pids = []
            for c in fav_cats:
                fav_pids.extend(cat_products[c])
            other_pids = []
            for c in cat_names:
                if c not in fav_cats:
                    other_pids.extend(cat_products[c])

            # Heavy interactions with favourite categories
            for _ in range(30):
                pid = random.choice(fav_pids) if fav_pids else random.choice(other_pids)
                etype = random.choices(
                    EVENT_TYPES, weights=[5, 3, 2], k=1
                )[0]
                ts = now - timedelta(
                    hours=random.randint(1, 168),
                    minutes=random.randint(0, 59),
                )
                db.add(
                    Event(
                        session_id=f"seed-{uid}-{random.randint(1, 999999)}",
                        user_id=uid,
                        event_type=etype,
                        product_id=pid,
                        timestamp=ts,
                        metadata_={},
                    )
                )
                event_count += 1

            # Light interactions with other categories
            for _ in range(10):
                pid = random.choice(other_pids) if other_pids else random.choice(fav_pids)
                ts = now - timedelta(
                    hours=random.randint(1, 168),
                    minutes=random.randint(0, 59),
                )
                db.add(
                    Event(
                        session_id=f"seed-{uid}-{random.randint(1, 999999)}",
                        user_id=uid,
                        event_type="view_item",
                        product_id=pid,
                        timestamp=ts,
                        metadata_={},
                    )
                )
                event_count += 1

        db.commit()
        print(f"Seeded {len(user_ids)} users and {event_count} events.")
        for uid in user_ids:
            print(f"  User {uid} prefers: {user_prefs[uid]}")


if __name__ == "__main__":
    seed_events()
