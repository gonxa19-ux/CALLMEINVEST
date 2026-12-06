"""Modo Termux/servidor: API + dashboard em http://localhost:8000 e ciclo automático."""
import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from sqlalchemy import desc, select

from app.analysis.explain import DISCLAIMER
from app.core.logging import setup_logging
from app.db import SessionLocal, init_db
from app.export import SITE_DIR
from app.models import CollectorRun, Signal
from app.run_once import main as run_cycle
from app.scheduler import build_scheduler


@asynccontextmanager
async def lifespan(app: FastAPI):
    setup_logging()
    init_db()
    sched = build_scheduler()
    sched.start()
    asyncio.create_task(run_cycle())   # primeira execução logo ao arrancar
    yield
    sched.shutdown()


app = FastAPI(title="InvestBot", lifespan=lifespan)


@app.get("/health")
def health():
    with SessionLocal() as db:
        last = db.scalar(select(CollectorRun).order_by(desc(CollectorRun.id)).limit(1))
    return {"ok": True, "last_run": last.finished_at if last else None,
            "last_stats": last.stats if last else None,
            "last_errors": last.errors if last else None, "disclaimer": DISCLAIMER}


@app.post("/admin/run")
async def trigger(digest: bool = False):
    """Força um ciclo completo já (útil para testar as chaves e os alertas)."""
    await run_cycle(digest)
    return {"ok": True}


@app.get("/api/signals")
def signals(limit: int = 50):
    with SessionLocal() as db:
        rows = db.scalars(select(Signal).order_by(desc(Signal.created_at)).limit(limit)).all()
    return [{"ticker": r.ticker, "action": r.action, "score": r.score, "confidence": r.confidence,
             "created_at": r.created_at, "reasons": r.reasons, "risks": r.risks, "sent": r.sent}
            for r in rows]


SITE_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/", StaticFiles(directory=SITE_DIR, html=True), name="site")
