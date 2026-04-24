"""Hybrid recommendation engine: collab + session-content + category + popularity."""

from __future__ import annotations

import numpy as np
from sqlalchemy import func
from sqlmodel import Session, select

from app.core.embeddings import cosine_similarity
from app.core.redis import (
    get_cached_recommendations,
    get_session_history,
    cache_session_recs,
)
from app.models import Event, Product

# ── Hybrid weights ──
W_COLLAB = 0.2
W_SESSION = 0.35
W_CATEGORY = 0.30
W_POPULARITY = 0.15


def _popularity_scores(db: Session) -> dict[int, float]:
    """Normalised popularity scores based on view_item count."""
    stmt = (
        select(Event.product_id, func.count(Event.id).label("cnt"))
        .where(Event.event_type == "view_item")
        .group_by(Event.product_id)
    )
    rows = db.exec(stmt).all()
    if not rows:
        return {}
    max_cnt = max(r[1] for r in rows)
    if max_cnt == 0:
        return {}
    return {r[0]: r[1] / max_cnt for r in rows}


def _collab_scores(user_id: int | None) -> dict[int, float]:
    """Rank-decay scores from cached collaborative filtering recs."""
    if user_id is None:
        return {}
    cached = get_cached_recommendations(user_id)
    if not cached:
        return {}
    n = len(cached)
    return {pid: 1.0 - (i / n) for i, pid in enumerate(cached)}


def _session_content_scores(
    session_id: str,
    all_products: list[Product],
) -> dict[int, float]:
    """Cosine similarity between the session centroid and each product embedding.
    Uses exponential decay to weight recent items more heavily.
    """
    history_ids = get_session_history(session_id)
    if not history_ids:
        return {}

    pid_to_product = {p.id: p for p in all_products}

    embeddings = []
    weights = []
    for i, pid in enumerate(history_ids):
        p = pid_to_product.get(pid)
        if p and p.embedding is not None:
            embeddings.append(p.embedding)
            weights.append(0.4 ** i)  # steep decay factor

    if not embeddings:
        return {}

    # Weighted mean session vector (centroid)
    centroid = np.average(embeddings, axis=0, weights=weights).tolist()

    scores: dict[int, float] = {}
    for p in all_products:
        if p.embedding is not None:
            sim = cosine_similarity(centroid, p.embedding)
            scores[p.id] = max(0.0, sim)
    return scores


def _category_affinity_scores(
    session_id: str,
    all_products: list[Product],
) -> dict[int, float]:
    """Boost products whose category matches what the user has been browsing.
    Weights recent categories exponentially higher.
    """
    history_ids = get_session_history(session_id)
    if not history_ids:
        return {}

    pid_to_product = {p.id: p for p in all_products}

    # Count categories in session history with exponential decay
    cat_weights: dict[int | None, float] = {}
    for i, pid in enumerate(history_ids):
        prod = pid_to_product.get(pid)
        if prod:
            cid = prod.category_id
            weight = 0.4 ** i
            cat_weights[cid] = cat_weights.get(cid, 0.0) + weight

    if not cat_weights:
        return {}

    total = sum(cat_weights.values())

    # Score each product by its category's share of recent history
    scores: dict[int, float] = {}
    for p in all_products:
        scores[p.id] = cat_weights.get(p.category_id, 0.0) / total

    return scores


def hybrid_recommend(
    session_id: str,
    db: Session,
    user_id: int | None = None,
    limit: int = 20,
) -> list[Product]:
    """Compute hybrid scores and return ranked product list.

    Always computes fresh scores (50 products is instant) so
    recommendations react immediately to new session history.
    """
    all_products = db.exec(select(Product)).all()
    if not all_products:
        return []

    # Products the user already viewed in this session – exclude from results
    history_ids = set(get_session_history(session_id))

    pop = _popularity_scores(db)
    collab = _collab_scores(user_id)
    session = _session_content_scores(session_id, all_products)
    category = _category_affinity_scores(session_id, all_products)

    has_session = bool(session)

    scored: list[tuple[int, float]] = []
    for p in all_products:
        pid = p.id

        # Skip products the user has already viewed
        if pid in history_ids:
            continue

        s_pop = pop.get(pid, 0.0)
        s_collab = collab.get(pid, 0.0)
        s_session = session.get(pid, 0.0)
        s_category = category.get(pid, 0.0)

        if has_session:
            score = (
                W_COLLAB * s_collab
                + W_SESSION * s_session
                + W_CATEGORY * s_category
                + W_POPULARITY * s_pop
            )
        else:
            score = 0.6 * s_collab + 0.4 * s_pop

        scored.append((pid, score))

    scored.sort(key=lambda x: x[1], reverse=True)
    top_ids = [pid for pid, _ in scored[:limit]]

    order = {pid: idx for idx, pid in enumerate(top_ids)}
    result = [p for p in all_products if p.id in order]
    result.sort(key=lambda p: order.get(p.id, 999))
    return result[:limit]


def rerank_session(session_id: str, db: Session, user_id: int | None = None):
    """Quick re-rank triggered after an important event; updates Redis cache."""
    all_products = db.exec(select(Product)).all()
    if not all_products:
        return

    history_ids = set(get_session_history(session_id))

    pop = _popularity_scores(db)
    collab = _collab_scores(user_id)
    session = _session_content_scores(session_id, all_products)
    category = _category_affinity_scores(session_id, all_products)
    has_session = bool(session)

    scored: list[tuple[int, float]] = []
    for p in all_products:
        pid = p.id
        if pid in history_ids:
            continue

        s_pop = pop.get(pid, 0.0)
        s_collab = collab.get(pid, 0.0)
        s_session = session.get(pid, 0.0)
        s_category = category.get(pid, 0.0)

        if has_session:
            score = (
                W_COLLAB * s_collab
                + W_SESSION * s_session
                + W_CATEGORY * s_category
                + W_POPULARITY * s_pop
            )
        else:
            score = 0.6 * s_collab + 0.4 * s_pop

        scored.append((pid, score))

    scored.sort(key=lambda x: x[1], reverse=True)
    top_ids = [pid for pid, _ in scored[:20]]
    cache_session_recs(session_id, top_ids)
