from app.providers.binance import BinancePositioning, BinancePrices
from app.providers.rss import RssNews
from app.providers.sec_edgar import SecEdgar13F  # noqa: F401
from app.providers.telegram_whales import TelegramWhales
from app.providers.yahoo import YahooPrices

# Tudo grátis e sem chaves (o Telegram é opcional).
NEWS_PROVIDERS = [RssNews]
PRICE_PROVIDERS = [YahooPrices, BinancePrices]
# SecEdgar13F fica disponível, mas desligado: a SEC bloqueia os servidores do GitHub (403).
ACTIVITY_PROVIDERS = [TelegramWhales]
POSITIONING_PROVIDERS = [BinancePositioning]
