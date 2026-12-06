"""Finnhub (plano grátis): notícias por empresa e transações de insiders (ações)."""
from datetime import datetime, timedelta, timezone

from app.config import is_crypto
from app.providers.base import ActivityProvider, InvestorActivity, NewsItem, NewsProvider

BASE = "https://finnhub.io/api/v1"


class _FinnhubMixin:
    name = "finnhub"

    def enabled(self) -> bool:
        return bool(self.settings.finnhub_api_key)

    def _p(self, **kw) -> dict:
        return {"token": self.settings.finnhub_api_key, **kw}


class FinnhubNews(_FinnhubMixin, NewsProvider):
    async def fetch_news(self, tickers: list[str]) -> list[NewsItem]:
        today = datetime.now(timezone.utc).date()
        frm = (today - timedelta(days=3)).isoformat()
        out: list[NewsItem] = []
        for t in tickers:
            if is_crypto(t):
                continue
            data = await self.http.get_json(f"{BASE}/company-news",
                                            self._p(symbol=t, **{"from": frm, "to": today.isoformat()}))
            for n in (data or [])[:20]:
                out.append(NewsItem(
                    source=n.get("source", "Finnhub"), provider=self.name,
                    title=n.get("headline", ""), url=n.get("url", ""),
                    published_at=datetime.fromtimestamp(n.get("datetime", 0), timezone.utc),
                    tickers=[t], summary=n.get("summary", ""),
                ))
        return out


class FinnhubInsiders(_FinnhubMixin, ActivityProvider):
    async def fetch_activity(self, tickers: list[str]) -> list[InvestorActivity]:
        out: list[InvestorActivity] = []
        for t in tickers:
            if is_crypto(t):
                continue
            d = await self.http.get_json(f"{BASE}/stock/insider-transactions", self._p(symbol=t),
                                         cache_ttl=3600)
            for tx in (d or {}).get("data", [])[:30]:
                code = tx.get("transactionCode")
                if code not in ("P", "S"):   # P = compra em mercado, S = venda
                    continue
                shares = abs(tx.get("change") or 0)
                price = tx.get("transactionPrice") or 0
                out.append(InvestorActivity(
                    ticker=t, kind="insider", actor=tx.get("name", "?"),
                    action="buy" if code == "P" else "sell",
                    value_usd=shares * price if price else None,
                    ts=datetime.fromisoformat(tx["transactionDate"]).replace(tzinfo=timezone.utc),
                    source_url=f"https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK={t}&type=4",
                    provider=self.name,
                ))
        return out
