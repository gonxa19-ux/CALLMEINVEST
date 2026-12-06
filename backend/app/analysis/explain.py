"""Explica cada sinal em português, só com os números calculados (nada inventado)."""
from datetime import datetime, timezone

from app.analysis.score import ScoreResult
from app.config import is_crypto

DISCLAIMER = "⚠️ Informação educativa, não é aconselhamento financeiro."
EMOJI = {"COMPRA": "📈", "VENDA": "📉", "MANTER": "⏸️", "OBSERVAR": "👀"}


def _n(x: float, d: int = 1) -> str:
    return f"{x:,.{d}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _plural(n: int, word: str) -> str:
    return f"{n} {word}{'' if n == 1 else 's'}"


def _pct(x: float) -> str:
    return ("+" if x >= 0 else "−") + _n(abs(x)) + "%"


def _usd(x: float) -> str:
    if x >= 1e9:
        return f"{_n(x / 1e9)}B$"
    if x >= 1e6:
        return f"{_n(x / 1e6)}M$"
    if x >= 1e3:
        return f"{_n(x / 1e3, 0)}k$"
    return f"{_n(x, 0)}$"


def _ago(ts: datetime, now: datetime) -> str:
    h = (now - ts).total_seconds() / 3600
    return f"há {int(h * 60)} min" if h < 1 else f"há {int(h)}h" if h < 48 else f"há {int(h / 24)} dias"


def build_reasons(r: ScoreResult, top_news: list[dict], now: datetime) -> tuple[list[str], list[str]]:
    f, c = r.facts, r.components
    reasons: list[tuple[float, str]] = []   # (relevância, texto)
    risks: list[str] = []

    if top_news:
        n = top_news[0]
        tone = "positiva" if (n.get("sentiment") or 0) > 0 else "negativa"
        reasons.append((abs(c.get("sentiment", 0)) + 0.3,
                        f"Notícia {tone}: \"{n['title'][:110]}\" ({n['source']}, {_ago(n['published_at'], now)})"))
    if "sentiment_avg" in f and f["news_count"] > 1:
        reasons.append((abs(c["sentiment"]),
                        f"Sentimento das notícias: {'+' if f['sentiment_avg'] >= 0 else '−'}"
                        f"{_n(abs(f['sentiment_avg']), 2)} ({f['news_count']} notícias recentes)"))
    if "change_5d_pct" in f:
        reasons.append((abs(c.get("momentum", 0)),
                        f"Preço {_pct(f['change_5d_pct'])} em 5 dias e {_pct(f['change_20d_pct'])} em 20 dias"))
    if "sma50" in f:
        p, m50, m200 = f["price"], f["sma50"], f["sma200"]
        if p > m50 and p > m200:
            txt = "Tendência de subida: acima das médias de 50 e 200 dias"
        elif p < m50 and p < m200:
            txt = "Tendência de queda: abaixo das médias de 50 e 200 dias"
        else:
            txt = "Tendência indefinida: entre as médias de 50 e 200 dias"
        reasons.append((abs(c.get("trend", 0)) * 0.8, txt))
    if "rsi" in f:
        rv = f["rsi"]
        label = "sobrevendido, pode recuperar" if rv < 30 else "sobrecomprado" if rv > 70 else "neutro"
        if c.get("rsi", 0) * r.score >= 0:   # só como razão se apoiar o sinal
            reasons.append((abs(c.get("rsi", 0)) * 0.7, f"RSI {_n(rv, 0)} ({label})"))
        if rv > 70:
            risks.append(f"RSI {_n(rv, 0)}, sobrecomprado: risco de correção a curto prazo")
        elif rv < 30 and r.score < 0:
            risks.append(f"RSI {_n(rv, 0)}, sobrevendido: pode haver um ressalto")
    inv = f.get("investors_30d") or {}
    if inv.get("buy") or inv.get("sell"):
        who = "Baleias" if is_crypto(r.ticker) else "Insiders e fundos"
        reasons.append((abs(c.get("investors", 0)) + 0.2,
                        f"{who} (30 dias): {_plural(inv['buy'], 'compra')} ({_usd(inv['buy_usd'])}) "
                        f"vs {_plural(inv['sell'], 'venda')} ({_usd(inv['sell_usd'])})"))
    pos = f.get("positioning")
    if pos:
        side = "mais long (a apostar na subida)" if pos["long_short_ratio"] > 1 else "mais short (a apostar na descida)"
        reasons.append((abs(c.get("positioning", 0)) + 0.1,
                        f"Traders de futuros {side}: rácio long/short {_n(pos['long_short_ratio'], 2)} "
                        f"({_pct(pos['ratio_change_pct'])} em 24h)"))
        if pos.get("funding_rate_pct") is not None and pos["funding_rate_pct"] > 0.03:
            risks.append("Funding alto: muita alavancagem em long, risco de liquidações em cascata")
    if f.get("volume_vs_avg20", 0) > 1.5:
        reasons.append((0.4, f"Volume {_n(f['volume_vs_avg20'])}x acima da média de 20 dias"))

    if r.confidence < 0.5:
        risks.append("Sinais mistos: confiança moderada")
    if is_crypto(r.ticker):
        risks.append("Cripto é muito volátil: define um stop-loss")
    if not risks:
        risks.append("Nenhum sinal garante resultados; investe só o que podes perder")

    reasons.sort(key=lambda x: -x[0])
    return [t for _, t in reasons[:5]], risks[:3]


def build_message(r: ScoreResult, top_news: list[dict], now: datetime | None = None) -> tuple[str, list, list]:
    now = now or datetime.now(timezone.utc)
    reasons, risks = build_reasons(r, top_news, now)
    lines = [f"{EMOJI.get(r.action, '')} *{r.ticker}* – Sinal: *{r.action}* "
             f"(confiança {int(r.confidence * 100)}%, score {_n(r.score)})", "", "*Porquê:*"]
    lines += [f"{i}) {t}" for i, t in enumerate(reasons, 1)] or ["(poucos dados)"]
    lines += ["", "*Riscos:* " + "; ".join(risks), "", DISCLAIMER]
    return "\n".join(lines), reasons, risks
