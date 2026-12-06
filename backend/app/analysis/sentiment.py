"""Sentimento de títulos de notícias sem IA paga: léxico financeiro simples (inglês).

Não é tão fino como um LLM, mas é grátis, rápido e corre em qualquer lado.
"""
import re

POSITIVE = {
    "beat": 1.0, "beats": 1.0, "surge": 1.0, "surges": 1.0, "soar": 1.0, "soars": 1.0,
    "jump": 0.8, "jumps": 0.8, "rally": 0.8, "rallies": 0.8, "record": 0.6, "upgrade": 1.0,
    "upgraded": 1.0, "upgrades": 1.0, "raises": 0.7, "raise": 0.5, "growth": 0.5, "profit": 0.5,
    "bullish": 1.0, "buyback": 0.8, "approval": 0.8, "approved": 0.8, "approves": 0.8,
    "partnership": 0.5, "outperform": 0.9, "strong": 0.5, "gains": 0.6, "gain": 0.5,
    "rises": 0.6, "rise": 0.5, "climbs": 0.6, "boost": 0.6, "boosts": 0.6, "tops": 0.7,
    "exceeds": 0.8, "expands": 0.5, "launches": 0.3, "wins": 0.6, "etf inflows": 0.9,
    "all-time high": 0.9, "adoption": 0.5, "dividend": 0.4,
}
NEGATIVE = {
    "miss": 1.0, "misses": 1.0, "plunge": 1.0, "plunges": 1.0, "drop": 0.7, "drops": 0.7,
    "falls": 0.7, "fall": 0.6, "slump": 0.9, "slumps": 0.9, "tumble": 0.9, "tumbles": 0.9,
    "downgrade": 1.0, "downgraded": 1.0, "downgrades": 1.0, "cut": 0.6, "cuts": 0.6,
    "lawsuit": 0.8, "sues": 0.8, "probe": 0.8, "investigation": 0.8, "loss": 0.6, "losses": 0.6,
    "bearish": 1.0, "recall": 0.8, "layoffs": 0.6, "fraud": 1.0, "hack": 1.0, "hacked": 1.0,
    "exploit": 1.0, "bankruptcy": 1.0, "delay": 0.5, "delays": 0.5, "warning": 0.7, "warns": 0.7,
    "weak": 0.6, "sell-off": 0.9, "selloff": 0.9, "crash": 1.0, "crashes": 1.0, "fine": 0.5,
    "fined": 0.8, "ban": 0.8, "bans": 0.8, "outflows": 0.8, "liquidations": 0.7, "decline": 0.6,
    "declines": 0.6, "concerns": 0.4, "slows": 0.5,
}
HIGH_IMPACT = ("earnings", "guidance", "sec", "fda", "acquisition", "acquire", "merger", "lawsuit",
               "bankruptcy", "hack", "exploit", "etf", "fed", "rate cut", "rate hike", "ceo",
               "downgrade", "upgrade", "investigation", "buyback", "split")
MEDIUM_IMPACT = ("analyst", "price target", "partnership", "launch", "contract", "deal", "revenue")

_NEGATORS = ("not", "no", "fails to", "failed to", "without")


def score_headline(text: str) -> tuple[float | None, str]:
    """Devolve (sentimento -1..1 ou None se neutro/sem pistas, impacto)."""
    t = " " + re.sub(r"\s+", " ", (text or "").lower()) + " "
    pos = neg = 0.0
    for lex, sign in ((POSITIVE, 1), (NEGATIVE, -1)):
        for word, w in lex.items():
            for m in re.finditer(rf"(?<![a-z]){re.escape(word)}(?![a-z])", t):
                before = t[max(0, m.start() - 14):m.start()]
                flip = any(f" {n} " in f" {before} " for n in _NEGATORS)
                if (sign > 0) != flip:
                    pos += w
                else:
                    neg += w
    impact = "alto" if any(k in t for k in HIGH_IMPACT) else \
             "médio" if any(k in t for k in MEDIUM_IMPACT) else "baixo"
    if pos + neg == 0:
        return None, impact
    return round((pos - neg) / (pos + neg), 2), impact
