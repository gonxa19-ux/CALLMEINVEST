"""Score por ativo (-100..100) → recomendação + confiança.

Cada componente é normalizado para -1..1. Componentes sem dados ficam de fora
e os pesos são renormalizados; a confiança baixa quando há poucos dados.
"""
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

from app.analysis.indicators import pct_change, rsi, sma, volume_ratio

WEIGHTS = {"sentiment": 0.25, "momentum": 0.20, "trend": 0.15, "rsi": 0.10,
           "investors": 0.20, "positioning": 0.15}

# Limiares de ação por perfil de risco
THRESHOLDS = {
    "conservador": {"buy": 45, "sell": -40},
    "moderado": {"buy": 35, "sell": -30},
    "agressivo": {"buy": 25, "sell": -20},
}

_IMPACT_W = {"alto": 3.0, "médio": 1.5, "medio": 1.5, "baixo": 1.0}


@dataclass
class ScoreResult:
    ticker: str
    score: float                    # -100..100
    action: str                     # COMPRA / MANTER / VENDA / OBSERVAR
    confidence: float               # 0..1
    components: dict = field(default_factory=dict)
    facts: dict = field(default_factory=dict)   # números passados ao LLM para a explicação


def _clip(x: float, lo: float = -1.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, x))


def sentiment_component(news: list[dict], now: datetime, half_life_h: float = 24) -> tuple[float | None, int]:
    """Média do sentimento ponderada por impacto e por quão recente é a notícia."""
    num = den = 0.0
    n = 0
    for item in news:
        s = item.get("sentiment")
        if s is None:
            continue
        age_h = max((now - item["published_at"]).total_seconds() / 3600, 0)
        w = _IMPACT_W.get(item.get("impact") or "baixo", 1.0) * 0.5 ** (age_h / half_life_h)
        num += s * w
        den += w
        n += 1
    return (num / den if den else None), n


def investors_component(activity: list[dict], now: datetime, days: int = 30) -> tuple[float | None, dict]:
    """Compras líquidas (em USD) de insiders, congressistas e baleias no período."""
    cutoff = now - timedelta(days=days)
    buy = sell = 0.0
    counts = {"buy": 0, "sell": 0}
    for a in activity:
        if a["ts"] < cutoff or a["action"] not in ("buy", "sell"):
            continue
        v = a.get("value_usd") or 50_000      # valor desconhecido → peso pequeno
        if a["kind"] == "insider" and a["action"] == "sell":
            v *= 0.4   # vendas de insiders são muitas vezes rotineiras (impostos, planos 10b5-1)
        if a["action"] == "buy":
            buy += v
        else:
            sell += v
        counts[a["action"]] += 1
    total = buy + sell
    if total == 0:
        return None, {**counts, "buy_usd": 0, "sell_usd": 0}
    return (buy - sell) / total, {**counts, "buy_usd": round(buy), "sell_usd": round(sell)}


def positioning_component(p: dict | None) -> float | None:
    """Top traders da Binance: rácio long/short, tendência do rácio e funding.

    Funding muito alto = demasiada gente alavancada em long → risco de queda (contrarian).
    """
    if not p:
        return None
    ls = p["long_short_ratio"]
    level = _clip((ls - 1) / 1.0)                    # rácio 2.0 → +1, 0.5 → -0.5
    trend = _clip(p.get("ratio_change", 0) / 0.15)   # +15% em 24h → +1
    val = 0.5 * level + 0.5 * trend
    fr = p.get("funding_rate")
    if fr is not None and fr > 0.0003:
        val -= _clip((fr - 0.0003) / 0.0007, 0, 1) * 0.6
    elif fr is not None and fr < -0.0002:
        val += 0.2                                   # shorts a pagar: possível short squeeze
    return _clip(val)


def compute_score(ticker: str, closes: list[float], volumes: list[float],
                  news: list[dict], activity: list[dict], profile: str = "moderado",
                  now: datetime | None = None, positioning: dict | None = None) -> ScoreResult:
    now = now or datetime.now(timezone.utc)
    comp: dict[str, float] = {}
    facts: dict = {"ticker": ticker}

    s, n_news = sentiment_component(news, now)
    facts["news_count"] = n_news
    if s is not None:
        comp["sentiment"] = _clip(s)
        facts["sentiment_avg"] = round(s, 2)

    ch5, ch20 = pct_change(closes, 5), pct_change(closes, 20)
    if ch5 is not None and ch20 is not None:
        comp["momentum"] = _clip((ch5 * 0.6 + ch20 * 0.4) / 0.10)   # ±10% → ±1
        facts["change_5d_pct"] = round(ch5 * 100, 2)
        facts["change_20d_pct"] = round(ch20 * 100, 2)

    m50, m200 = sma(closes, 50), sma(closes, 200)
    if m50 and m200 and closes:
        above = (closes[-1] > m50) + (closes[-1] > m200) + (m50 > m200)
        comp["trend"] = (above - 1.5) / 1.5
        facts.update(price=round(closes[-1], 4), sma50=round(m50, 4), sma200=round(m200, 4))

    r = rsi(closes)
    if r is not None:
        # Sobrecomprado (>70) puxa para baixo, sobrevendido (<30) puxa para cima
        comp["rsi"] = _clip((50 - r) / 30)
        facts["rsi"] = round(r, 1)

    inv, inv_facts = investors_component(activity, now)
    facts["investors_30d"] = inv_facts
    if inv is not None:
        comp["investors"] = _clip(inv)

    pc = positioning_component(positioning)
    if pc is not None:
        comp["positioning"] = pc
        facts["positioning"] = {
            "long_short_ratio": round(positioning["long_short_ratio"], 2),
            "ratio_change_pct": round(positioning.get("ratio_change", 0) * 100, 1),
            "funding_rate_pct": round(positioning["funding_rate"] * 100, 4)
            if positioning.get("funding_rate") is not None else None,
        }

    vr = volume_ratio(volumes)
    if vr is not None:
        facts["volume_vs_avg20"] = round(vr, 2)

    if not comp:
        return ScoreResult(ticker, 0.0, "OBSERVAR", 0.0, comp, facts)

    wsum = sum(WEIGHTS[k] for k in comp)
    raw = sum(comp[k] * WEIGHTS[k] for k in comp) / wsum
    # Volume anormal amplifica a convicção do sinal (até 1.3x)
    if vr and vr > 1.5:
        raw = _clip(raw * min(1 + (vr - 1.5) * 0.2, 1.3))
    score = round(raw * 100, 1)

    coverage = wsum / sum(WEIGHTS.values())
    signs = [v for v in comp.values() if abs(v) > 0.1]
    agreement = abs(sum(1 if v > 0 else -1 for v in signs)) / len(signs) if signs else 0
    confidence = round(_clip(coverage * (0.4 + 0.6 * agreement) * min(1, abs(raw) * 2 + 0.3), 0, 1), 2)

    th = THRESHOLDS.get(profile, THRESHOLDS["moderado"])
    if confidence < 0.35:
        action = "OBSERVAR"
    elif score >= th["buy"]:
        action = "COMPRA"
    elif score <= th["sell"]:
        action = "VENDA"
    else:
        action = "MANTER"

    return ScoreResult(ticker, score, action, confidence,
                       {k: round(v, 3) for k, v in comp.items()}, facts)
