"""CryptoPanic: notícias de cripto, já com votos da comunidade (bullish/bearish)."""
from datetime import datetime

from app.config import is_crypto
from app.providers.base import NewsItem, NewsProvider

BASE = "https://cryptopanic.com/api/v1/posts/"


class CryptoPanicNews(NewsProvider):
    name = "cryptopanic"

    def enabled(self) -> bool:
        return bool(self.settings.cryptopanic_api_key)

    async def fetch_news(self, tickers: list[str]) -> list[NewsItem]:
        coins = [t for t in tickers if is_crypto(t)]
        if not coins:
            return []
        d = await self.http.get_json(BASE, {
            "auth_token": self.settings.cryptopanic_api_key,
            "currencies": ",".join(coins), "public": "true", "kind": "news",
        }, cache_ttl=300)
        out: list[NewsItem] = []
        for p in (d or {}).get("results", []):
            tks = [c["code"] for c in p.get("currencies") or [] if c.get("code") in coins]
            votes = p.get("votes") or {}
            pos, neg = votes.get("positive", 0), votes.get("negative", 0)
            hint = (pos - neg) / (pos + neg) if pos + neg >= 3 else None
            out.append(NewsItem(
                source=(p.get("source") or {}).get("title", "CryptoPanic"), provider=self.name,
                title=p.get("title", ""), url=p.get("url", ""),
                published_at=datetime.fromisoformat(p["published_at"].replace("Z", "+00:00")),
                tickers=tks or coins[:1], sentiment=hint,
            ))
        return out
