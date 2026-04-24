"""
Train a collaborative-filtering model (TruncatedSVD on user×item interaction
matrix) and push per-user top-N recommendations into Redis.

Usage (from backend/):
    python -m scripts.train_collaborative
"""

import sys
from pathlib import Path

# Ensure backend root is importable
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import numpy as np
from scipy.sparse import csr_matrix
from sklearn.decomposition import TruncatedSVD
from sqlmodel import Session, select

from app.core.config import settings
from app.core.redis import cache_recommendations
from app.database.session import engine
from app.models import Event

# ── Weights for implicit signals ────────────────────────────────────────
EVENT_WEIGHTS = {
    "view_item": 1.0,
    "click_item": 2.0,
    "add_to_cart": 4.0,
}

N_FACTORS = 20   # SVD components
TOP_N = 20       # recommendations per user
CACHE_TTL = 3600 # seconds


def load_interactions(db: Session):
    """Return list of (user_id, product_id, weight) tuples."""
    events = db.exec(
        select(Event).where(Event.user_id.isnot(None))  # type: ignore[union-attr]
    ).all()

    interactions = []
    for e in events:
        w = EVENT_WEIGHTS.get(e.event_type, 1.0)
        interactions.append((e.user_id, e.product_id, w))
    return interactions


def build_matrix(interactions):
    """Build sparse user×item matrix and return (matrix, user_ids, item_ids)."""
    if not interactions:
        return None, [], []

    user_ids_set = sorted({i[0] for i in interactions})
    item_ids_set = sorted({i[1] for i in interactions})

    user_idx = {uid: idx for idx, uid in enumerate(user_ids_set)}
    item_idx = {iid: idx for idx, iid in enumerate(item_ids_set)}

    rows, cols, data = [], [], []
    for uid, iid, w in interactions:
        rows.append(user_idx[uid])
        cols.append(item_idx[iid])
        data.append(w)

    mat = csr_matrix(
        (data, (rows, cols)),
        shape=(len(user_ids_set), len(item_ids_set)),
    )
    return mat, user_ids_set, item_ids_set


def train_and_cache():
    with Session(engine) as db:
        interactions = load_interactions(db)

    if not interactions:
        print("No user interactions found — skipping training.")
        return

    mat, user_ids, item_ids = build_matrix(interactions)
    if mat is None:
        print("Empty interaction matrix — skipping.")
        return

    n_components = min(N_FACTORS, mat.shape[0] - 1, mat.shape[1] - 1)
    if n_components < 1:
        print("Not enough data for SVD — need at least 2 users and 2 items.")
        return

    print(f"Training SVD with {n_components} factors on {mat.shape} matrix …")
    svd = TruncatedSVD(n_components=n_components, random_state=42)
    user_features = svd.fit_transform(mat)         # (n_users, n_components)
    item_features = svd.components_.T              # (n_items, n_components)

    # Predicted scores: user_features @ item_features.T
    scores = user_features @ item_features.T       # (n_users, n_items)

    cached_count = 0
    for u_idx, uid in enumerate(user_ids):
        user_scores = scores[u_idx]
        # Zero out items the user already interacted with heavily
        already_seen = set(mat[u_idx].indices)
        for idx in already_seen:
            user_scores[idx] = -1e9  # suppress

        top_indices = np.argsort(user_scores)[::-1][:TOP_N]
        top_product_ids = [int(item_ids[i]) for i in top_indices if user_scores[i] > -1e9]

        if top_product_ids:
            cache_recommendations(uid, top_product_ids, ttl=CACHE_TTL)
            cached_count += 1

    print(f"Cached recommendations for {cached_count} users (TTL={CACHE_TTL}s).")
    print(f"Explained variance ratio: {svd.explained_variance_ratio_.sum():.2%}")


if __name__ == "__main__":
    train_and_cache()
