from collections.abc import Generator

from sqlalchemy import event, text
from sqlmodel import Session, create_engine

from app.core.config import settings

engine = create_engine(settings.DATABASE_URL, echo=False)


# Ensure pgvector extension exists before tables are created
@event.listens_for(engine, "connect")
def _enable_pgvector(dbapi_conn, connection_record):
    cursor = dbapi_conn.cursor()
    cursor.execute("CREATE EXTENSION IF NOT EXISTS vector")
    cursor.execute("COMMIT")
    cursor.close()


def get_db() -> Generator[Session, None, None]:
    with Session(engine) as session:
        yield session

