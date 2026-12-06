"""Orquestra todos os providers e grava na BD.

Cada provider corre isolado: se uma API falhar, regista o erro e continua.
"""
import asyncio
from datetime import datetime, timezone

from sqlalchemy import select

from app.config import get_settings
from app.core.http import HttpClient
from app.core.logging import get_logger
from app.db import SessionLocal
from app.models import Activity, CollectorRun, News, PositioningRow, Price
from app.providers import (ACTIVITY_PROVIDERS, NEWS_PROVIDERS, POSITIONING_PROVIDERS,
                           PRICE_PROVIDERS)

log = get_logger("collector")


async def _safe(label: str, coro, errors: list):
    try:
        return await coro
    except Exception as exc:  # noqa: BLE001 — queremos isolar qualquer falha
        log.error("Provider %s falhou: %s", label, exc)
        errors.append({"provider": label, "error": str(exc)[:300]})
        return []


async def collect_once() -> dict:
    settings = get_settings()
    tickers = settings.tickers
    http = HttpClient()
    errors: list = []
    stats = {"news": 0, "prices": 0, "activity": 0, "positioning": 0}
    started = datetime.now(timezone.utc)

    try:
        news_ps = [p(http, settings) for p in NEWS_PROVIDERS]
        price_ps = [p(http, settings) for p in PRICE_PROVIDERS]
        act_ps = [p(http, settings) for p in ACTIVITY_PROVIDERS]
        pos_ps = [p(http, settings) for p in POSITIONING_PROVIDERS]

        news_jobs = [_safe(p.name, p.fetch_news(tickers), errors) for p in news_ps if p.enabled()]
        act_jobs = [_safe(p.name, p.fetch_activity(tickers), errors) for p in act_ps if p.enabled()]
        pos_jobs = [_safe(p.name, p.fetch_positioning(tickers), errors) for p in pos_ps if p.enabled()]
        price_jobs = []
        for t in tickers:
            prov = next((p for p in price_ps if p.enabled() and p.supports(t)), None)
            if prov:
                price_jobs.append(_safe(f"{prov.name}:{t}", prov.fetch_prices(t), errors))

        news_res, act_res, price_res, pos_res = await asyncio.gather(
            asyncio.gather(*news_jobs), asyncio.gather(*act_jobs),
            asyncio.gather(*price_jobs), asyncio.gather(*pos_jobs))

        with SessionLocal() as db:
            seen_urls = set()
            for batch in news_res:
                for n in batch:
                    if not n.url or n.url in seen_urls:
                        continue
                    seen_urls.add(n.url)
                    if db.scalar(select(News.id).where(News.url == n.url)):
                        continue
                    db.add(News(url=n.url, title=n.title[:500], summary=n.summary, source=n.source,
                                provider=n.provider, tickers=n.tickers, published_at=n.published_at,
                                sentiment=n.sentiment, impact=n.impact))
                    stats["news"] += 1

            for batch in price_res:
                for b in batch:
                    exists = db.scalar(select(Price.id).where(Price.ticker == b.ticker, Price.ts == b.ts))
                    if exists:
                        continue
                    db.add(Price(ticker=b.ticker, ts=b.ts, open=b.open, high=b.high,
                                 low=b.low, close=b.close, volume=b.volume))
                    stats["prices"] += 1

            for batch in act_res:
                for a in batch:
                    exists = db.scalar(select(Activity.id).where(
                        Activity.ticker == a.ticker, Activity.kind == a.kind, Activity.actor == a.actor,
                        Activity.action == a.action, Activity.ts == a.ts))
                    if exists:
                        continue
                    db.add(Activity(ticker=a.ticker, kind=a.kind, actor=a.actor, action=a.action,
                                    value_usd=a.value_usd, ts=a.ts, source_url=a.source_url,
                                    provider=a.provider))
                    stats["activity"] += 1

            for batch in pos_res:
                for p in batch:
                    exists = db.scalar(select(PositioningRow.id).where(
                        PositioningRow.ticker == p.ticker, PositioningRow.ts == p.ts))
                    if exists:
                        continue
                    db.add(PositioningRow(ticker=p.ticker, ts=p.ts, long_short_ratio=p.long_short_ratio,
                                          ratio_change=p.ratio_change, funding_rate=p.funding_rate,
                                          oi_change=p.oi_change))
                    stats["positioning"] += 1

            db.add(CollectorRun(started_at=started, finished_at=datetime.now(timezone.utc),
                                stats=stats, errors=errors))
            db.commit()
    finally:
        await http.close()

    log.info("Recolha concluída: %s | erros: %d", stats, len(errors))
    return {"stats": stats, "errors": errors}


if __name__ == "__main__":
    from app.core.logging import setup_logging
    from app.db import init_db
    setup_logging()
    init_db()
    print(asyncio.run(collect_once()))
