"""Inicia sessão no Telegram uma única vez (para ler o canal público do Whale Alert).

    python -m app.tools.telegram_login

Pede o teu número e o código que o Telegram te envia. No fim mostra uma
"session string": cola-a no segredo TELEGRAM_SESSION_STRING do GitHub.
Guarda-a como uma password: dá acesso à tua conta Telegram.
"""
import asyncio

from telethon import TelegramClient
from telethon.sessions import StringSession

from app.config import get_settings


async def main() -> None:
    s = get_settings()
    if not (s.telegram_api_id and s.telegram_api_hash):
        raise SystemExit("Preenche TELEGRAM_API_ID e TELEGRAM_API_HASH no .env (de https://my.telegram.org)")
    async with TelegramClient(StringSession(), s.telegram_api_id, s.telegram_api_hash) as client:
        me = await client.get_me()
        print(f"\nSessão iniciada como {me.first_name}.\n")
        print("TELEGRAM_SESSION_STRING (cola no GitHub → Settings → Secrets):\n")
        print(client.session.save())


if __name__ == "__main__":
    asyncio.run(main())
