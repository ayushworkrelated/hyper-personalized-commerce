from datetime import datetime

from fastapi import APIRouter, BackgroundTasks, Depends
from sqlmodel import Session

from app.api.v1.auth import get_optional_user
from app.core.redis import push_session_event
from app.database.session import get_db
from app.models import Event, EventCreate, EventRead, User
from app.services.recommender import rerank_session

router = APIRouter()

RERANK_EVENTS = {"view_item", "add_to_cart"}


def _do_rerank(session_id: str, user_id: int | None):
    from app.database.session import engine
    from sqlmodel import Session as S

    with S(engine) as db:
        rerank_session(session_id, db, user_id=user_id)


@router.post("", response_model=EventRead, status_code=201)
def track_event(
    payload: EventCreate,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: User | None = Depends(get_optional_user),
):
    # Use authenticated user_id if available, else use payload's
    user_id = current_user.id if current_user else payload.user_id

    event = Event(
        session_id=payload.session_id,
        user_id=user_id,
        event_type=payload.event_type,
        product_id=payload.product_id,
        timestamp=payload.timestamp or datetime.utcnow(),
        metadata_=payload.metadata_ or {},
    )
    db.add(event)
    db.commit()
    db.refresh(event)

    push_session_event(payload.session_id, payload.product_id)

    if payload.event_type in RERANK_EVENTS:
        background_tasks.add_task(_do_rerank, payload.session_id, user_id)

    return event
