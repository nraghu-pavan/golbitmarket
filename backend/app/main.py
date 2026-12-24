"""FastAPI app. Locally it also serves the built React app from frontend/dist."""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select

from . import config
from .db import SessionLocal, init_db
from .routers import accounts, admin, auth_routes, public, sync


# Create tables at import time too: serverless platforms may skip lifespan events.
init_db()


@asynccontextmanager
async def lifespan(_: FastAPI):
    if config.LOAD_SAMPLE_IF_EMPTY:
        from .models import Trade, User
        from .sample import load_sample_data
        with SessionLocal() as db:
            user = db.scalars(select(User).order_by(User.id).limit(1)).first()
            if user and db.scalar(select(Trade.id).where(Trade.owner_id == user.id).limit(1)) is None:
                load_sample_data(db, user.id)
    yield


app = FastAPI(title="GB-Pips Trading Journal API", version="1.0.0", lifespan=lifespan)
app.add_middleware(GZipMiddleware, minimum_size=1000)
app.add_middleware(CORSMiddleware, allow_origins=config.CORS_ORIGINS, allow_credentials=False,
                   allow_methods=["*"], allow_headers=["*"])

app.include_router(public.router)
app.include_router(admin.router)
app.include_router(auth_routes.router)
app.include_router(accounts.router)
app.include_router(sync.router)


@app.get("/api", include_in_schema=False)
def api_root():
    return {"name": "GB-Pips Trading Journal API", "docs": "/docs"}


# ---- serve the built frontend (single port for local use) ----
_dist = config.FRONTEND_DIST
if (_dist / "index.html").exists():
    if (_dist / "assets").exists():
        app.mount("/assets", StaticFiles(directory=_dist / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str):
        if path.startswith("api/"):
            return JSONResponse({"detail": "Not found"}, status_code=404)
        f = (_dist / path).resolve()
        if path and f.is_file() and _dist.resolve() in f.parents:
            return FileResponse(f)
        return FileResponse(_dist / "index.html")
