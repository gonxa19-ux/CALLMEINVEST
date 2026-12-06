"""Modo Termux/servidor: corre o mesmo ciclo do GitHub Actions em intervalos regulares."""
from apscheduler.schedulers.asyncio import AsyncIOScheduler

from app.config import get_settings
from app.run_once import main as run_cycle


def build_scheduler() -> AsyncIOScheduler:
    s = get_settings()
    sched = AsyncIOScheduler(timezone=s.timezone)
    sched.add_job(run_cycle, "interval", minutes=s.collect_interval_minutes, id="cycle",
                  max_instances=1, coalesce=True)
    return sched
