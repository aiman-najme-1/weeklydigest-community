"""Serve the local reader. Only an explicit same-origin action fetches publisher feeds."""

import threading
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import __version__
from .config import ROOT, load_sources
from .engine import build_digest
from .examples import sample_articles
from .feeds import fetch_feed

Language = Literal["en", "ru", "ar"]


def create_app(
    *,
    sources: Path | None = None,
    db_path: Path | None = None,
    offline: bool = False,
    fetcher=fetch_feed,
    clock=time.monotonic,
) -> FastAPI:
    app = FastAPI(
        title="WeeklyDigest Community", version=__version__, docs_url=None, redoc_url=None
    )
    feeds = [] if offline else load_sources(sources)
    cache = db_path or Path.home() / ".weeklydigest" / "cache.sqlite3"
    gate = threading.Lock()
    last: dict[str, float] = {}
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1"])

    @app.middleware("http")
    async def local_only(request: Request, call_next):
        blocked = False
        if request.method != "GET" and request.url.path.startswith("/api/"):
            origin = request.headers.get("origin")
            blocked = (
                request.headers.get("x-weeklydigest") != "reader"
                or (origin and origin != str(request.base_url).rstrip("/"))
                or request.headers.get("sec-fetch-site", "same-origin")
                not in {"same-origin", "none"}
            )
        response = Response(status_code=403) if blocked else await call_next(request)
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; base-uri 'none'; frame-ancestors 'none'; "
            "form-action 'none'; object-src 'none'; connect-src 'self'"
        )
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Cache-Control"] = "no-store"
        return response

    @app.get("/")
    def home():
        return FileResponse(ROOT / "static" / "index.html")

    @app.get("/api/health")
    def health():
        return {"version": __version__, "status": "ok", "offline": offline}

    @app.get("/api/digest/{language}")
    def sample(language: Language):
        now = datetime.now(UTC)
        result = build_digest(
            [], language=language, now=now, db_path=cache, samples=sample_articles(now)
        )
        return dict(result, live_available=any(f["language"] == language for f in feeds))

    @app.post("/api/digest/{language}")
    def read_publishers(language: Language, refresh: bool = False):
        if not any(f["language"] == language for f in feeds):
            raise HTTPException(403, "edition_unavailable")
        if not gate.acquire(blocking=False):
            raise HTTPException(409, "reader_busy")
        try:
            now = clock()
            if now - last.get(language, float("-inf")) < 30:
                raise HTTPException(429, "please_wait", headers={"Retry-After": "30"})
            last[language] = now
            result = build_digest(
                feeds,
                language=language,
                now=datetime.now(UTC),
                db_path=cache,
                refresh=refresh,
                fetcher=fetcher,
            )
            return dict(result, live_available=True)
        finally:
            gate.release()

    app.mount("/static", StaticFiles(directory=ROOT / "static"), name="static")
    return app
