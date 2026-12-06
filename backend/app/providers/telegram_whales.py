"""Baleias cripto grátis: lê o canal público do Whale Alert no Telegram.

Precisa de uma conta Telegram normal + API ID/hash grátis de https://my.telegram.org.
Primeira vez: `python -m app.tools.telegram_login` (pede o número e o código).

Heurística: baleia envia PARA uma exchange → possível venda;
retira DE uma exchange → possível acumulação.
"""
import re
from datetime import datetime, timedelta, timezone

from app.providers.base import ActivityProvider, InvestorActivity

PATTERN = re.compile(
    r"([\d,\.]+)\s+#(\w+)\s+\(([\d,\.]+)\s+USD\)\s+transferred\s+from\s+(.+?)\s+to\s+(.+?)(?:\n|$)",
    re.IGNORECASE,
)


def _num(s: str) -> float:
    return float(s.replace(",", ""))


def _is_exchange(side: str) -> bool:
    side = side.strip().lower()
    return side.startswith("#") and "unknown" not in side


def parse_whale_message(text: str, ts: datetime, url: str = "") -> InvestorActivity | None:
    m = PATTERN.search(text or "")
    if not m:
        return None
    _, symbol, usd, src, dst = m.groups()
    from_ex, to_ex = _is_exchange(src), _is_exchange(dst)
    if from_ex == to_ex:
        return None   # carteira→carteira ou exchange→exchange: sem sinal claro
    return InvestorActivity(
        ticker=symbol.upper(), kind="whale",
        actor=(dst if to_ex else src).strip().lstrip("#"),
        action="sell" if to_ex else "buy",
        value_usd=_num(usd), ts=ts, source_url=url, provider="telegram_whales",
    )


class TelegramWhales(ActivityProvider):
    name = "telegram_whales"

    def enabled(self) -> bool:
        return bool(self.settings.telegram_api_id and self.settings.telegram_api_hash)

    async def fetch_activity(self, tickers: list[str]) -> list[InvestorActivity]:
        from telethon import TelegramClient   # import tardio: só é preciso se estiver ativo

        wanted = {t.upper() for t in tickers}
        since = datetime.now(timezone.utc) - timedelta(hours=24)
        channel = self.settings.telegram_whale_channel
        client = TelegramClient(self.settings.telegram_session, self.settings.telegram_api_id,
                                self.settings.telegram_api_hash)
        await client.connect()
        try:
            if not await client.is_user_authorized():
                raise RuntimeError("Sessão Telegram não iniciada: corre `python -m app.tools.telegram_login`")
            out = []
            async for msg in client.iter_messages(channel, limit=200):
                if msg.date < since:
                    break
                act = parse_whale_message(msg.message or "", msg.date,
                                          f"https://t.me/{channel}/{msg.id}")
                if act and act.ticker in wanted:
                    out.append(act)
            return out
        finally:
            await client.disconnect()
