from app.providers.binance import BinancePositioning, BinancePrices
from app.providers.rss import RssNews
from app.providers.sec_edgar import SecEdgar13F
from app.providers.telegram_whales import TelegramWhales
from app.providers.yahoo import YahooPrices

# Tudo grátis e sem chaves (o Telegram é opcional).
NEWS_PROVIDERS = [RssNews]
PRICE_PROVIDERS = [YahooPrices, BinancePrices]
ACTIVITY_PROVIDERS = [SecEdgar13F, TelegramWhales]
POSITIONING_PROVIDERS = [BinancePositioning]
