"""Notícias grátis por RSS (sem conta nem chave).

- Ações: feed do Yahoo Finance por ticker.
- Cripto: feeds da CoinDesk, Cointelegraph e Decrypt, filtrados pelo nome da moeda.
"""
import re
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from datetime import datetime, timezone

from app.config import CRYPTO_SYMBOLS, is_crypto
from app.core.logging import get_logger
from app.providers.base import NewsItem, NewsProvider

log = get_logger("rss")

YAHOO_RSS = "https://feeds.finance.yahoo.com/rss/2.0/headline"
CRYPTO_FEEDS = {
    "CoinDesk": "https://www.coindesk.com/arc/outboundfeeds/rss/",
    "Cointelegraph": "https://cointelegraph.com/rss",
    "Decrypt": "https://decrypt.co/feed",
}
UA = {"User-Agent": "Mozilla/5.0 (compatible; InvestBot/1.0; +https://github.com)"}
_TAG = re.compile(r"<[^>]+>")


def parse_rss(xml_text: str, source: str) -> list[dict]:
    """Devolve [{title, url, summary, published_at, source}] de um feed RSS 2.0."""
    try:
        root = ET.fromstring(xml_text.strip().encode("utf-8"))
    except ET.ParseError:
        return []
    out = []
    for item in root.iter("item"):
        title = (item.findtext("title") or "").strip()
        link = (item.findtext("link") or "").strip()
        if not title or not link:
            continue
        pub = item.findtext("pubDate")
        try:
            ts = parsedate_to_datetime(pub) if pub else datetime.now(timezone.utc)
            if ts.tzinfo is None:
                ts = ts.replace(tzinfo=timezone.utc)
        except (TypeError, ValueError):
            ts = datetime.now(timezone.utc)
        summary = _TAG.sub("", item.findtext("description") or "").strip()[:500]
        out.append({"title": title, "url": link, "summary": summary, "published_at": ts, "source": source})
    return out


def crypto_mentions(text: str, ticker: str) -> bool:
    name = CRYPTO_SYMBOLS[ticker].split("-")[0]
    t = text.lower()
    return bool(re.search(rf"(?<![a-z]){re.escape(name)}(?![a-z])", t)
                or re.search(rf"(?<![A-Za-z]){re.escape(ticker)}(?![A-Za-z])", text))


class RssNews(NewsProvider):
    name = "rss"

    def enabled(self) -> bool:
        return True

    async def fetch_news(self, tickers: list[str]) -> list[NewsItem]:
        out: list[NewsItem] = []
        for t in tickers:
            if is_crypto(t):
                continue
            try:
                xml = await self.http.get_text(YAHOO_RSS, {"s": t, "region": "US", "lang": "en-US"},
                                               headers=UA, cache_ttl=600)
            except Exception as exc:  # noqa: BLE001
                log.warning("RSS Yahoo falhou para %s: %s", t, str(exc)[:120])
                continue
            for n in parse_rss(xml, "Yahoo Finance")[:15]:
                out.append(NewsItem(source=n["source"], provider=self.name, title=n["title"], url=n["url"],
                                    published_at=n["published_at"], tickers=[t], summary=n["summary"]))

        coins = [t for t in tickers if is_crypto(t)]
        if coins:
            for source, url in CRYPTO_FEEDS.items():
                try:
                    xml = await self.http.get_text(url, headers=UA, cache_ttl=600)
                except Exception as exc:  # noqa: BLE001
                    log.warning("RSS %s falhou: %s", source, str(exc)[:120])
                    continue
                for n in parse_rss(xml, source)[:40]:
                    text = f"{n['title']} {n['summary']}"
                    tks = [c for c in coins if crypto_mentions(text, c)]
                    if tks:
                        out.append(NewsItem(source=source, provider=self.name, title=n["title"], url=n["url"],
                                            published_at=n["published_at"], tickers=tks, summary=n["summary"]))
        return out
