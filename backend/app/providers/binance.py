"""Binance (grátis, sem chave).

- BinancePrices: velas diárias de cripto (spot).
- BinancePositioning: o que os grandes traders estão a fazer em futuros:
  rácio long/short dos top traders, variação do open interest e funding rate.
"""
from datetime import datetime, timezone

from app.config import is_crypto
from app.providers.base import Positioning, PositioningProvider, PriceBar, PriceProvider

SPOT = "https://api.binance.com/api/v3/klines"
FUT = "https://fapi.binance.com"


def _sym(ticker: str) -> str:
    return f"{ticker.upper()}USDT"


class BinancePrices(PriceProvider):
    name = "binance"

    def enabled(self) -> bool:
        return True

    def supports(self, ticker: str) -> bool:
        return is_crypto(ticker)

    async def fetch_prices(self, ticker: str, days: int = 250) -> list[PriceBar]:
        d = await self.http.get_json(SPOT, {"symbol": _sym(ticker), "interval": "1d",
                                            "limit": min(days, 1000)}, cache_ttl=600)
        return [PriceBar(ticker, datetime.fromtimestamp(k[0] / 1000, timezone.utc),
                         float(k[1]), float(k[2]), float(k[3]), float(k[4]), float(k[7]))
                for k in d or []]   # k[7] = volume em USDT


class BinancePositioning(PositioningProvider):
    name = "binance_futures"

    def enabled(self) -> bool:
        return True

    async def fetch_positioning(self, tickers: list[str]) -> list[Positioning]:
        out = []
        for t in tickers:
            if not is_crypto(t):
                continue
            s = _sym(t)
            ls = await self.http.get_json(f"{FUT}/futures/data/topLongShortPositionRatio",
                                          {"symbol": s, "period": "4h", "limit": 7}, cache_ttl=600)
            oi = await self.http.get_json(f"{FUT}/futures/data/openInterestHist",
                                          {"symbol": s, "period": "4h", "limit": 7}, cache_ttl=600)
            fr = await self.http.get_json(f"{FUT}/fapi/v1/premiumIndex", {"symbol": s}, cache_ttl=300)
            if not ls:
                continue
            first, last = float(ls[0]["longShortRatio"]), float(ls[-1]["longShortRatio"])
            oi_change = None
            if oi and len(oi) >= 2:
                a, b = float(oi[0]["sumOpenInterestValue"]), float(oi[-1]["sumOpenInterestValue"])
                oi_change = b / a - 1 if a else None
            out.append(Positioning(
                ticker=t,
                ts=datetime.fromtimestamp(int(ls[-1]["timestamp"]) / 1000, timezone.utc),
                long_short_ratio=last,
                ratio_change=(last / first - 1) if first else 0.0,
                funding_rate=float(fr["lastFundingRate"]) if fr and fr.get("lastFundingRate") else None,
                oi_change=oi_change,
                provider=self.name,
            ))
        return out
