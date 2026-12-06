"""Yahoo Finance (grátis, sem chave): velas diárias de ações via endpoint público de gráficos."""
from datetime import datetime, timezone

from app.config import is_crypto
from app.providers.base import PriceBar, PriceProvider

BASE = "https://query1.finance.yahoo.com/v8/finance/chart/{ticker}"
UA = {"User-Agent": "Mozilla/5.0 (Linux; Android 14) InvestBot/1.0"}


class YahooPrices(PriceProvider):
    name = "yahoo"

    def enabled(self) -> bool:
        return True

    def supports(self, ticker: str) -> bool:
        return not is_crypto(ticker)

    async def fetch_prices(self, ticker: str, days: int = 250) -> list[PriceBar]:
        d = await self.http.get_json(BASE.format(ticker=ticker),
                                     {"range": "1y" if days <= 250 else "2y", "interval": "1d"},
                                     headers=UA, cache_ttl=600)
        res = ((d or {}).get("chart") or {}).get("result") or []
        if not res:
            return []
        r = res[0]
        q = r["indicators"]["quote"][0]
        bars = []
        for i, ts in enumerate(r.get("timestamp") or []):
            c = q["close"][i]
            if c is None:
                continue
            bars.append(PriceBar(ticker, datetime.fromtimestamp(ts, timezone.utc),
                                 q["open"][i] or c, q["high"][i] or c, q["low"][i] or c, c,
                                 q["volume"][i] or 0.0))
        return bars[-days:]
