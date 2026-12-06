"""Interfaces comuns a todos os providers. Cada fonte implementa uma ou mais."""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime

from app.core.http import HttpClient


@dataclass
class NewsItem:
    source: str            # "Reuters", "CoinDesk", ...
    provider: str          # "finnhub", "newsapi", ...
    title: str
    url: str
    published_at: datetime
    tickers: list[str] = field(default_factory=list)
    summary: str = ""
    sentiment: float | None = None   # -1..1 (preenchido na fase 2)
    impact: str | None = None        # baixo/médio/alto


@dataclass
class PriceBar:
    ticker: str
    ts: datetime
    open: float
    high: float
    low: float
    close: float
    volume: float


@dataclass
class InvestorActivity:
    """Movimento de um investidor relevante: insider, fundo, congressista ou baleia."""
    ticker: str
    kind: str              # insider | fund_13f | congress | whale
    actor: str             # nome do insider/fundo/político, ou "whale"
    action: str            # buy | sell
    value_usd: float | None
    ts: datetime
    source_url: str = ""
    provider: str = ""


@dataclass
class Positioning:
    """Posicionamento dos grandes traders em futuros (Binance)."""
    ticker: str
    ts: datetime
    long_short_ratio: float        # >1 = top traders mais long do que short
    ratio_change: float            # variação do rácio nas últimas ~24h
    funding_rate: float | None     # por 8h; muito alto = mercado demasiado alavancado em long
    oi_change: float | None        # variação do open interest nas últimas ~24h
    provider: str = ""


class Provider(ABC):
    name: str = "base"

    def __init__(self, http: HttpClient, settings):
        self.http = http
        self.settings = settings

    @abstractmethod
    def enabled(self) -> bool:
        """False se faltar a chave de API — o collector salta este provider."""


class NewsProvider(Provider):
    @abstractmethod
    async def fetch_news(self, tickers: list[str]) -> list[NewsItem]: ...


class PriceProvider(Provider):
    @abstractmethod
    def supports(self, ticker: str) -> bool: ...

    @abstractmethod
    async def fetch_prices(self, ticker: str, days: int = 250) -> list[PriceBar]: ...


class ActivityProvider(Provider):
    @abstractmethod
    async def fetch_activity(self, tickers: list[str]) -> list[InvestorActivity]: ...


class PositioningProvider(Provider):
    @abstractmethod
    async def fetch_positioning(self, tickers: list[str]) -> list[Positioning]: ...
