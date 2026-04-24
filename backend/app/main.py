from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlmodel import SQLModel

from app.api.v1.auth import router as auth_router
from app.api.v1.health import router as health_router
from app.api.v1.products import router as products_router
from app.api.v1.recommendations import router as recommendations_router
from app.api.v1.tracking import router as tracking_router
from app.api.v1.users import router as users_router
from app.database.session import engine
from app.models import Category, Event, Product, User  # noqa: F401 – register tables


@asynccontextmanager
async def lifespan(app: FastAPI):
    SQLModel.metadata.create_all(engine)
    yield


app = FastAPI(title="Hyper-Personalized Commerce API", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router, prefix="/api/v1/auth", tags=["auth"])
app.include_router(health_router, prefix="/api/v1", tags=["health"])
app.include_router(products_router, prefix="/api/v1/products", tags=["products"])
app.include_router(users_router, prefix="/api/v1/users", tags=["users"])
app.include_router(tracking_router, prefix="/api/track", tags=["tracking"])
app.include_router(recommendations_router, prefix="/api/v1/recommend", tags=["recommendations"])


@app.get("/health")
def root_health():
    return {"status": "ok"}
