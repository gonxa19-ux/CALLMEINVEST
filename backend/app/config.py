from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "sqlite:///./investbot.db"
    collect_interval_minutes: int = 30
    watchlist: str = "AAPL,NVDA,MSFT,TSLA,BTC,ETH,SOL"
    timezone: str = "Europe/Lisbon"
    risk_profile: str = "moderado"          # conservador | moderado | agressivo

    # SEC exige um contacto no User-Agent (não precisa de conta)
    sec_user_agent: str = "InvestBot investbot-github@users.noreply.github.com"

    # Baleias via canal público do Whale Alert no Telegram (opcional)
    telegram_api_id: int = 0
    telegram_api_hash: str = ""
    telegram_session_string: str = ""       # usado no GitHub Actions
    telegram_session_file: str = "telegram.session"
    telegram_whale_channel: str = "whale_alert_io"

    # Alertas grátis (opcionais): app ntfy no telemóvel e/ou notificação Termux
    ntfy_topic: str = ""                    # nome secreto do canal, ex: investbot-x7k2p9
    notify_termux: bool = True              # notificação Android (só no Termux)
    max_alerts_per_day: int = 10
    digest_hour: int = 8

    @property
    def tickers(self) -> list[str]:
        return [t.strip().upper() for t in self.watchlist.split(",") if t.strip()]

    @property
    def telegram_session(self):
        if self.telegram_session_string:
            from telethon.sessions import StringSession
            return StringSession(self.telegram_session_string)
        return self.telegram_session_file


CRYPTO_SYMBOLS = {
    "BTC": "bitcoin", "ETH": "ethereum", "SOL": "solana", "BNB": "binancecoin",
    "XRP": "ripple", "ADA": "cardano", "DOGE": "dogecoin", "AVAX": "avalanche-2",
    "LINK": "chainlink", "DOT": "polkadot",
}


def is_crypto(ticker: str) -> bool:
    return ticker.upper() in CRYPTO_SYMBOLS


@lru_cache
def get_settings() -> Settings:
    return Settings()
