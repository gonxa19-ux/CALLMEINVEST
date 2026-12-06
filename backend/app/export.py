"""Exporta os dados para site/data.json, lido pelo dashboard estático (GitHub Pages)."""
import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy import desc, select

from app.analysis.explain import DISCLAIMER
from app.config import get_settings, is_crypto
from app.db import SessionLocal
from app.models import News, Price, Signal

SITE_DIR = Path(os.environ.get("SITE_DIR", Path(__file__).resolve().parents[2] / "site"))


def _iso(dt: datetime | None) -> str | None:
    if dt is None:
        return None
    return (dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)).isoformat()


def export_dashboard() -> Path:
    s = get_settings()
    now = datetime.now(timezone.utc)
    data = {"generated_at": now.isoformat(), "disclaimer": DISCLAIMER, "watchlist": s.tickers,
            "assets": [], "news": [], "performance": []}
    with SessionLocal() as db:
        for t in s.tickers:
            prices = db.scalars(select(Price).where(Price.ticker == t)
                                .order_by(desc(Price.ts)).limit(120)).all()[::-1]
            sigs = db.scalars(select(Signal).where(Signal.ticker == t)
                              .order_by(desc(Signal.created_at)).limit(50)).all()
            last_price = prices[-1].close if prices else None
            data["assets"].append({
                "ticker": t, "type": "cripto" if is_crypto(t) else "ação", "price": last_price,
                "closes": [[_iso(p.ts), round(p.close, 6)] for p in prices],
                "signal": None if not sigs else {
                    "action": sigs[0].action, "score": sigs[0].score, "confidence": sigs[0].confidence,
                    "reasons": sigs[0].reasons, "risks": sigs[0].risks, "at": _iso(sigs[0].created_at)},
            })
            # Desempenho: sinais de COMPRA/VENDA alterados (não repetidos) vs preço atual
            prev = None
            for sig in reversed(sigs):
                if sig.action in ("COMPRA", "VENDA") and sig.action != prev and sig.price_at_signal and last_price:
                    ret = last_price / sig.price_at_signal - 1
                    if sig.action == "VENDA":
                        ret = -ret
                    data["performance"].append({"ticker": t, "action": sig.action, "at": _iso(sig.created_at),
                                                "price": sig.price_at_signal, "now": last_price,
                                                "return_pct": round(ret * 100, 2)})
                prev = sig.action

        news = db.scalars(select(News).where(News.published_at >= now - timedelta(days=3))
                          .order_by(desc(News.published_at)).limit(80)).all()
        data["news"] = [{"title": n.title, "url": n.url, "source": n.source, "tickers": n.tickers,
                         "type": "cripto" if any(is_crypto(x) for x in n.tickers or []) else "ação",
                         "at": _iso(n.published_at), "sentiment": n.sentiment, "impact": n.impact}
                        for n in news]

    SITE_DIR.mkdir(parents=True, exist_ok=True)
    out = SITE_DIR / "data.json"
    out.write_text(json.dumps(data, ensure_ascii=False, indent=1))
    return out
