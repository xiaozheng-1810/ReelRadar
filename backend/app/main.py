from __future__ import annotations

import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select

from .api_auth import router as auth_router
from .api_core import router as core_router
from .api_manage import router as manage_router
from .config import mock_crawl_enabled, settings
from .database import SessionLocal, init_db
from .models import FilterSchema
from .services.filters import default_schema
from .services.jobs import crawl_manager
from .services.scheduler import scheduler_service
from .utils import utcnow


def _seed_schema() -> None:
    db = SessionLocal()
    try:
        existing = db.scalar(select(FilterSchema.id).limit(1))
        if not existing:
            schema = default_schema()
            db.add(FilterSchema(source_url=settings.target_url, version=schema["version"], schema=schema, detected_at=utcnow()))
            db.commit()
    finally:
        db.close()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    _seed_schema()
    crawl_manager.recover_stuck_jobs()
    scheduler_enabled = not mock_crawl_enabled() and os.getenv("CMM_DISABLE_SCHEDULER", "").lower() not in {"1", "true", "yes"}
    if scheduler_enabled:
        scheduler_service.start()
    try:
        yield
    finally:
        if scheduler_enabled:
            scheduler_service.stop()


app = FastAPI(title="归领素材雷达", version="1.0.0", lifespan=lifespan, docs_url="/api/docs", openapi_url="/api/openapi.json")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173", "http://localhost:8765", "http://127.0.0.1:8765"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router)
app.include_router(core_router)
app.include_router(manage_router)


@app.get("/api/health")
def health() -> dict:
    return {
        "ok": True,
        "service": "chanmama-live-video-dashboard",
        "version": app.version,
        "data_dir": str(settings.data_dir),
        "frontend_built": settings.static_dir.exists() and (settings.static_dir / "index.html").exists(),
        "mock_crawl": mock_crawl_enabled(),
    }


static_dir = settings.static_dir
if static_dir.exists() and (static_dir / "assets").exists():
    app.mount("/assets", StaticFiles(directory=str(static_dir / "assets")), name="assets")


@app.get("/{full_path:path}", include_in_schema=False)
def spa_fallback(full_path: str):
    if full_path.startswith("api/") or full_path == "api":
        raise HTTPException(status_code=404, detail="接口不存在")
    dist = settings.static_dir
    if not dist.exists() or not (dist / "index.html").exists():
        return JSONResponse(
            status_code=503,
            content={
                "detail": "前端尚未构建。开发环境请运行 frontend 的 npm run dev；生产环境请先 npm run build。",
                "api_docs": "/api/docs",
            },
        )
    requested = (dist / full_path).resolve()
    try:
        requested.relative_to(dist.resolve())
        if full_path and requested.is_file():
            return FileResponse(requested)
    except Exception:
        pass
    return FileResponse(dist / "index.html")
