# pyrefly: ignore [missing-import]
from fastapi import FastAPI
# pyrefly: ignore [missing-import]
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.database.db import Base, engine, SessionLocal
from app.database import bootstrap as bs
from app.api.routes import router

Base.metadata.create_all(bind=engine)

from contextlib import asynccontextmanager

@asynccontextmanager
async def lifespan(app: FastAPI):
    db = SessionLocal()
    try:
        bs.bootstrap(db)
    finally:
        db.close()
    yield

app = FastAPI(
    title="ControlPlane.ai",
    description="A model-agnostic real-time AI control layer — risk-adaptive checking, "
                 "policy gate, human review, and a learning loop.",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router)



@app.get("/")
def root():
    return {
        "service": "ControlPlane.ai",
        "demo_mode": settings.DEMO_MODE,
        "live_mode_available": settings.LIVE_MODE_AVAILABLE,
        "docs": "/docs",
    }
