"""Análise depois de cada recolha: sentimento → score → sinal → alerta. E o resumo diário."""
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from sqlalchemy import desc, select

from app.analysis.explain import DISCLAIMER, EMOJI, build_message
from app.analysis.score import compute_score
from app.analysis.sentiment import score_headline
from app.config import get_settings
from app.core.logging import get_logger
from app.db import SessionLocal
from app.models import Activity, Meta, News, PositioningRow, Price, Signal
from app.notify import notify

log = get_logger("pipeline")


def _utc(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def analyze_news(db) -> int:
    rows = db.scalars(select(News).where(News.analyzed.is_(False))).all()
    for n in rows:
        s, impact = score_headline(f"{n.title}. {n.summary[:300]}")
        if n.sentiment is None:
            n.sentiment = s
        n.impact = n.impact or impact
        n.analyzed = True
    return len(rows)


def _alerts_sent_today(db, tz: ZoneInfo) -> int:
    start = datetime.now(tz).replace(hour=0, minute=0, second=0, microsecond=0).astimezone(timezone.utc)
    return len(db.scalars(select(Signal.id).where(Signal.sent.is_(True), Signal.created_at >= start)).all())


async def run_analysis() -> list[dict]:
    s = get_settings()
    tz = ZoneInfo(s.timezone)
    now = datetime.now(timezone.utc)
    out = []
    with SessionLocal() as db:
        analyze_news(db)
        db.flush()
        sent_today = _alerts_sent_today(db, tz)

        recent_news = db.scalars(select(News).where(News.published_at >= now - timedelta(days=3))).all()
        recent_act = db.scalars(select(Activity).where(Activity.ts >= now - timedelta(days=30))).all()

        for t in s.tickers:
            prices = db.scalars(select(Price).where(Price.ticker == t).order_by(Price.ts)).all()
            news = [{"title": n.title, "source": n.source, "url": n.url, "sentiment": n.sentiment,
                     "impact": n.impact, "published_at": _utc(n.published_at)}
                    for n in recent_news if t in (n.tickers or [])]
            act = [{"kind": a.kind, "action": a.action, "value_usd": a.value_usd, "ts": _utc(a.ts)}
                   for a in recent_act if a.ticker == t]
            pos_row = db.scalar(select(PositioningRow).where(PositioningRow.ticker == t)
                                .order_by(desc(PositioningRow.ts)).limit(1))
            pos = None
            if pos_row and now - _utc(pos_row.ts) < timedelta(hours=12):
                pos = {"long_short_ratio": pos_row.long_short_ratio, "ratio_change": pos_row.ratio_change,
                       "funding_rate": pos_row.funding_rate}

            r = compute_score(t, [p.close for p in prices], [p.volume for p in prices], news, act,
                              profile=s.risk_profile, now=now, positioning=pos)
            top = sorted([n for n in news if n["sentiment"] is not None],
                         key=lambda n: ({"alto": 3, "médio": 2}.get(n["impact"], 1),
                                        abs(n["sentiment"]), n["published_at"]), reverse=True)[:1]
            msg, reasons, risks = build_message(r, top, now)

            last = db.scalar(select(Signal).where(Signal.ticker == t).order_by(desc(Signal.created_at)).limit(1))
            changed = last is None or last.action != r.action
            should_alert = r.action in ("COMPRA", "VENDA") and changed and sent_today < s.max_alerts_per_day

            sig = Signal(ticker=t, created_at=now, action=r.action, score=r.score, confidence=r.confidence,
                         price_at_signal=prices[-1].close if prices else None, components=r.components,
                         reasons=reasons, risks=risks, message=msg, sent=False)
            db.add(sig)
            if should_alert and await notify(msg, title=f"InvestBot: {t} {r.action}"):
                sig.sent = True
                sent_today += 1
            out.append({"ticker": t, "action": r.action, "score": r.score,
                        "confidence": r.confidence, "alerted": sig.sent})
        db.commit()
    log.info("Análise: %s", out)
    return out


async def send_daily_digest() -> str:
    """Top 5 oportunidades (pelo último sinal de cada ativo)."""
    s = get_settings()
    with SessionLocal() as db:
        latest = []
        for t in s.tickers:
            sig = db.scalar(select(Signal).where(Signal.ticker == t).order_by(desc(Signal.created_at)).limit(1))
            if sig:
                latest.append(sig)
    latest.sort(key=lambda x: abs(x.score) * x.confidence, reverse=True)
    lines = ["☀️ *Resumo do dia — InvestBot*", ""]
    for sig in latest[:5]:
        why = sig.reasons[0] if sig.reasons else ""
        lines.append(f"{EMOJI.get(sig.action, '')} *{sig.ticker}* {sig.action} "
                     f"({int(sig.confidence * 100)}%) — {why}")
    if len(lines) == 2:
        lines.append("Ainda sem sinais. Corre a recolha primeiro.")
    lines += ["", DISCLAIMER]
    text = "\n".join(lines)
    await notify(text, title="InvestBot: resumo do dia")
    return text


async def maybe_send_digest() -> bool:
    """Envia o resumo uma vez por dia, na primeira execução a partir da hora configurada."""
    s = get_settings()
    local = datetime.now(ZoneInfo(s.timezone))
    if local.hour < s.digest_hour:
        return False
    today = local.date().isoformat()
    with SessionLocal() as db:
        row = db.get(Meta, "last_digest")
        if row and row.value == today:
            return False
        await send_daily_digest()
        if row:
            row.value = today
        else:
            db.add(Meta(key="last_digest", value=today))
        db.commit()
    return True


def prune(days_news: int = 14, days_signals: int = 120) -> None:
    """Mantém a base de dados pequena (importante para a cache do GitHub)."""
    now = datetime.now(timezone.utc)
    with SessionLocal() as db:
        for n in db.scalars(select(News).where(News.published_at < now - timedelta(days=days_news))):
            db.delete(n)
        for a in db.scalars(select(Activity).where(Activity.ts < now - timedelta(days=60))):
            db.delete(a)
        for p in db.scalars(select(PositioningRow).where(PositioningRow.ts < now - timedelta(days=14))):
            db.delete(p)
        old = now - timedelta(days=days_signals)
        for sig in db.scalars(select(Signal).where(Signal.created_at < old)):
            db.delete(sig)
        db.commit()
