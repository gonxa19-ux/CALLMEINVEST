from app.providers.binance import BinancePositioning, BinancePrices
from app.providers.cryptopanic import CryptoPanicNews
from app.providers.finnhub import FinnhubInsiders, FinnhubNews
from app.providers.sec_edgar import SecEdgar13F
from app.providers.telegram_whales import TelegramWhales
from app.providers.yahoo import YahooPrices

# Tudo grátis. Fontes sem chave configurada são ignoradas automaticamente.
NEWS_PROVIDERS = [FinnhubNews, CryptoPanicNews]
PRICE_PROVIDERS = [YahooPrices, BinancePrices]
ACTIVITY_PROVIDERS = [FinnhubInsiders, SecEdgar13F, TelegramWhales]
POSITIONING_PROVIDERS = [BinancePositioning]
