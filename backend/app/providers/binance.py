"""Dados de cripto grátis, sem chave.

- BinancePrices: velas diárias via data-api.binance.vision (o espelho público de dados
  de mercado da Binance, que também funciona a partir dos servidores do GitHub nos EUA).
- BinancePositioning: posicionamento em futuros (rácio long/short, open interest, funding).
  Tenta a Binance; se estiver bloqueada (erro 451 nos EUA), usa a OKX.
"""
from datetime import datetime, timezone

from app.config import is_crypto
from app.core.logging import get_logger

log = get_logger("binance")
from app.providers.base import Positioning, PositioningProvider, PriceBar, PriceProvider

SPOT = "https://data-api.binance.vision/api/v3/klines"
OKX = "https://www.okx.com/api/v5"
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
        use_okx = False
        for t in tickers:
            if not is_crypto(t):
                continue
            p = None
            if not use_okx:
                try:
                    p = await self._binance(t)
                except Exception as exc:  # noqa: BLE001
                    log.info("Binance futuros indisponível (%s); a usar OKX", str(exc)[:80])
                    use_okx = True
            if use_okx:
                try:
                    p = await self._okx(t)
                except Exception as exc:  # noqa: BLE001
                    log.warning("OKX falhou para %s: %s", t, str(exc)[:120])
            if p:
                out.append(p)
        return out

    async def _binance(self, t: str) -> Positioning | None:
        s = _sym(t)
        ls = await self.http.get_json(f"{FUT}/futures/data/topLongShortPositionRatio",
                                      {"symbol": s, "period": "4h", "limit": 7}, cache_ttl=600)
        if not ls:
            return None
        oi = await self.http.get_json(f"{FUT}/futures/data/openInterestHist",
                                      {"symbol": s, "period": "4h", "limit": 7}, cache_ttl=600)
        fr = await self.http.get_json(f"{FUT}/fapi/v1/premiumIndex", {"symbol": s}, cache_ttl=300)
        first, last = float(ls[0]["longShortRatio"]), float(ls[-1]["longShortRatio"])
        oi_change = None
        if oi and len(oi) >= 2:
            a, b = float(oi[0]["sumOpenInterestValue"]), float(oi[-1]["sumOpenInterestValue"])
            oi_change = b / a - 1 if a else None
        return Positioning(
            ticker=t, ts=datetime.fromtimestamp(int(ls[-1]["timestamp"]) / 1000, timezone.utc),
            long_short_ratio=last, ratio_change=(last / first - 1) if first else 0.0,
            funding_rate=float(fr["lastFundingRate"]) if fr and fr.get("lastFundingRate") else None,
            oi_change=oi_change, provider="binance")

    async def _okx(self, t: str) -> Positioning | None:
        """OKX: rácio long/short de contas, open interest e funding (dados em ordem decrescente)."""
        ls = await self.http.get_json(f"{OKX}/rubik/stat/contracts/long-short-account-ratio",
                                      {"ccy": t.upper(), "period": "1H"}, cache_ttl=600)
        rows = (ls or {}).get("data") or []
        if len(rows) < 2:
            return None
        rows = rows[:25][::-1]                     # últimas ~24h (1H), da mais antiga para a mais recente
        first, last = float(rows[0][1]), float(rows[-1][1])
        oi_change = None
        oi = await self.http.get_json(f"{OKX}/rubik/stat/contracts/open-interest-volume",
                                      {"ccy": t.upper(), "period": "1H"}, cache_ttl=600)
        oir = ((oi or {}).get("data") or [])[:25][::-1]
        if len(oir) >= 2 and float(oir[0][1]):
            oi_change = float(oir[-1][1]) / float(oir[0][1]) - 1
        fr = await self.http.get_json(f"{OKX}/public/funding-rate",
                                      {"instId": f"{t.upper()}-USDT-SWAP"}, cache_ttl=300)
        frd = ((fr or {}).get("data") or [{}])[0]
        return Positioning(
            ticker=t, ts=datetime.fromtimestamp(int(rows[-1][0]) / 1000, timezone.utc),
            long_short_ratio=last, ratio_change=(last / first - 1) if first else 0.0,
            funding_rate=float(frd["fundingRate"]) if frd.get("fundingRate") else None,
            oi_change=oi_change, provider="okx")
