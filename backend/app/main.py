import time
from collections import defaultdict
from contextlib import asynccontextmanager

from backend.app.api.admin import router as admin_router
from backend.app.api.customer import router as customer_router
from backend.app.api.eval import router as eval_router
from backend.app.api.health import router as health_router
from backend.app.api.owner import router as owner_router
from backend.app.api.simulator import router as simulator_router
from backend.app.api.track import router as track_router
from backend.app.config import get_settings
from backend.app.db.base import Base
from backend.app.db.session import engine
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from starlette.responses import JSONResponse

settings = get_settings()

# Per-IP rate limiting tracking: max 60 req/min (or 30 req/min in DEMO_MODE)
_IP_REQUEST_HISTORY: dict[str, list[float]] = defaultdict(list)
RATE_LIMIT_PER_MINUTE = 60


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Attempt Alembic migration on startup, fallback to Base.metadata.create_all
    try:
        from alembic.config import Config

        from alembic import command

        alembic_cfg = Config("backend/alembic.ini")
        command.upgrade(alembic_cfg, "head")
    except Exception:
        Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title="Order Desk API",
    description="Human-in-the-loop voice order desk for small food sellers",
    version="0.1.0",
    lifespan=lifespan,
)


@app.middleware("http")
async def rate_limit_middleware(request: Request, call_next):
    # Exempt health checks, root, and openapi docs
    if request.url.path in ("/api/health", "/docs", "/openapi.json", "/", "/redoc"):
        return await call_next(request)

    client_ip = request.client.host if request.client else "127.0.0.1"
    now = time.time()
    history = _IP_REQUEST_HISTORY[client_ip]

    cutoff = now - 60.0
    _IP_REQUEST_HISTORY[client_ip] = [t for t in history if t > cutoff]

    limit = 30 if settings.DEMO_MODE else RATE_LIMIT_PER_MINUTE
    if len(_IP_REQUEST_HISTORY[client_ip]) >= limit:
        return JSONResponse(
            status_code=429,
            content={"detail": "Too many requests. Please slow down."},
        )

    _IP_REQUEST_HISTORY[client_ip].append(now)
    return await call_next(request)


# CORS middleware
origins = [
    settings.FRONTEND_ORIGIN,
    settings.PUBLIC_BASE_URL,
    "http://localhost:5173",
    "http://localhost:3000",
    "http://127.0.0.1:5173",
]
deduped_origins = list(dict.fromkeys([o for o in origins if o]))

app.add_middleware(
    CORSMiddleware,
    allow_origins=deduped_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(health_router, prefix="/api", tags=["Health"])
app.include_router(admin_router, prefix="/api", tags=["Admin"])
app.include_router(simulator_router, prefix="/api", tags=["Simulator"])
app.include_router(customer_router, prefix="/api", tags=["Customer"])
app.include_router(owner_router, prefix="/api", tags=["Owner"])
app.include_router(eval_router, prefix="/api", tags=["Eval"])
app.include_router(track_router, prefix="/api", tags=["Tracking"])


@app.get("/")
def root():
    return {
        "service": "Order Desk API",
        "status": "running",
        "docs_url": "/docs",
    }
