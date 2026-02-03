from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from redis import Redis
from app.config import get_settings
from app.database import SessionLocal, Base, engine
from app.api import public, auth, premium, admin

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Modern lifespan context manager for startup/shutdown events.
    Recommended by FastAPI over deprecated @app.on_event decorators.
    """
    # Startup: Create tables
    Base.metadata.create_all(bind=engine)
    yield
    # Shutdown: Cleanup can be added here if needed
    pass


app = FastAPI(
    title=settings.app_name,
    description="Plagiarism Detection & AI Indication System (Freemium)",
    version="1.0.0",
    docs_url="/docs" if settings.debug else None,
    redoc_url="/redoc" if settings.debug else None,
    lifespan=lifespan,
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(public.router, prefix="/public", tags=["Public"])
app.include_router(auth.router, prefix="/auth", tags=["Authentication"])
app.include_router(premium.router, prefix="/premium", tags=["Premium"])
app.include_router(admin.router, prefix="/admin", tags=["Admin"])

# Mount static files for uploads
from fastapi.staticfiles import StaticFiles
import os
os.makedirs(settings.uploads_path, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=settings.uploads_path), name="uploads")


@app.get("/", tags=["Health"])
async def root():
    """Health check endpoint."""
    return {
        "name": settings.app_name,
        "version": "1.0.0",
        "status": "healthy"
    }


@app.get("/health", tags=["Health"])
async def health_check():
    """Detailed health check."""
    db_status = "connected"
    redis_status = "connected"

    try:
        with SessionLocal() as db:
            db.execute(text("SELECT 1"))
    except SQLAlchemyError:
        db_status = "error"
    except Exception:
        db_status = "error"

    try:
        Redis.from_url(settings.redis_url).ping()
    except Exception:
        redis_status = "error"

    overall = "healthy" if db_status == "connected" and redis_status == "connected" else "degraded"

    return {
        "status": overall,
        "database": db_status,
        "redis": redis_status
    }
