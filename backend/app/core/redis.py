"""Redis helpers: user recs cache + session history & session recs."""

import json

import redis

from app.core.config import settings

pool = redis.ConnectionPool.from_url(settings.REDIS_URL, decode_responses=True)

SESSION_TTL = 1800  # 30 minutes


def get_redis() -> redis.Redis:
    return redis.Redis(connection_pool=pool)


# ── Per-user collaborative recs (Phase 5) ──


def cache_recommendations(user_id: int, product_ids: list[int], ttl: int = 3600):
    """Store per-user recommendation list in Redis with a TTL."""
    r = get_redis()
    key = f"recs:user:{user_id}"
    r.set(key, json.dumps(product_ids), ex=ttl)


def get_cached_recommendations(user_id: int) -> list[int] | None:
    """Retrieve cached recommendation list for a user, or None if missing."""
    r = get_redis()
    key = f"recs:user:{user_id}"
    data = r.get(key)
    if data is None:
        return None
    return json.loads(data)


# ── Session history (Phase 6) ──


def push_session_event(session_id: str, product_id: int, max_len: int = 20):
    """Push a product to the session's recent-history list (capped)."""
    r = get_redis()
    key = f"recs:session:{session_id}:history"
    r.lpush(key, product_id)
    r.ltrim(key, 0, max_len - 1)
    r.expire(key, SESSION_TTL)


def get_session_history(session_id: str) -> list[int]:
    """Return the last N product IDs viewed in this session."""
    r = get_redis()
    key = f"recs:session:{session_id}:history"
    items = r.lrange(key, 0, -1)
    return [int(x) for x in items]


# ── Session-level recommendation cache (Phase 6) ──


def cache_session_recs(session_id: str, scored_ids: list[int], ttl: int = SESSION_TTL):
    """Store session-level recommendations as an ordered list."""
    r = get_redis()
    key = f"recs:session:{session_id}"
    r.set(key, json.dumps(scored_ids), ex=ttl)


def get_session_recs(session_id: str) -> list[int] | None:
    """Retrieve session-level recommendations, or None if missing."""
    r = get_redis()
    key = f"recs:session:{session_id}"
    data = r.get(key)
    if data is None:
        return None
    return json.loads(data)
