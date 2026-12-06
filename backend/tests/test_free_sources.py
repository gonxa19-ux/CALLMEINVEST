from datetime import datetime, timedelta, timezone

from app.analysis.explain import build_message
from app.analysis.score import compute_score, positioning_component
from app.analysis.sentiment import score_headline
from app.providers.telegram_whales import parse_whale_message

NOW = datetime(2026, 12, 6, 12, tzinfo=timezone.utc)


# ---------- Baleias (canal Telegram do Whale Alert) ----------
def test_whale_to_exchange_is_sell():
    a = parse_whale_message("🚨 🚨 1,200 #BTC (118,456,789 USD) transferred from unknown wallet to #Binance", NOW)
    assert a.ticker == "BTC" and a.action == "sell" and a.actor == "Binance"
    assert a.value_usd == 118_456_789


def test_whale_from_exchange_is_buy():
    a = parse_whale_message("25,000 #ETH (92,100,000 USD) transferred from #Coinbase to unknown wallet", NOW)
    assert a.action == "buy" and a.ticker == "ETH"


def test_whale_wallet_to_wallet_ignored():
    assert parse_whale_message("500 #BTC (49,000,000 USD) transferred from unknown wallet to unknown wallet", NOW) is None
    assert parse_whale_message("1,000,000,000 #USDT minted at Tether Treasury", NOW) is None


# ---------- Sentimento por léxico ----------
def test_headline_sentiment():
    s, imp = score_headline("Nvidia beats earnings estimates, raises guidance")
    assert s > 0.5 and imp == "alto"
    s, _ = score_headline("Tesla shares plunge after downgrade")
    assert s < -0.5
    s, _ = score_headline("Apple to hold event next week")
    assert s is None


def test_negation_flips():
    s, _ = score_headline("Company fails to beat expectations")
    assert s < 0


# ---------- Posicionamento Binance ----------
def test_positioning_component():
    bull = positioning_component({"long_short_ratio": 1.8, "ratio_change": 0.12, "funding_rate": 0.0001})
    bear = positioning_component({"long_short_ratio": 0.7, "ratio_change": -0.10, "funding_rate": 0.0001})
    crowded = positioning_component({"long_short_ratio": 1.8, "ratio_change": 0.12, "funding_rate": 0.0012})
    assert bull > 0.5 and bear < 0 and crowded < bull
    assert positioning_component(None) is None


# ---------- Mensagem final ----------
def test_message_has_reasons_risks_and_disclaimer():
    closes = [100 * (1.004 ** i) for i in range(220)]
    news = [{"title": "Bitcoin ETF inflows hit record", "source": "CoinDesk", "url": "u",
             "sentiment": 0.9, "impact": "alto", "published_at": NOW - timedelta(hours=2)}]
    act = [{"kind": "whale", "action": "buy", "value_usd": 90e6, "ts": NOW - timedelta(hours=5)}]
    pos = {"long_short_ratio": 1.6, "ratio_change": 0.08, "funding_rate": 0.0001}
    r = compute_score("BTC", closes, [1e9] * 220, news, act, now=NOW, positioning=pos)
    msg, reasons, risks = build_message(r, news, NOW)
    assert r.action == "COMPRA"
    assert "*BTC*" in msg and "Porquê" in msg and "não é aconselhamento financeiro" in msg
    assert any("futuros" in x for x in reasons)
    assert any("CoinDesk" in x for x in reasons)
    assert any("stop-loss" in x for x in risks)
    assert 3 <= len(reasons) <= 5
    print("\n" + msg)


# ---------- Notícias RSS ----------
from app.providers.rss import crypto_mentions, parse_rss  # noqa: E402

RSS = """<?xml version="1.0"?><rss version="2.0"><channel><title>x</title>
<item><title>Nvidia beats earnings estimates</title><link>https://ex.com/a</link>
<description>&lt;p&gt;Strong &lt;b&gt;quarter&lt;/b&gt;&lt;/p&gt;</description>
<pubDate>Sun, 06 Dec 2026 14:00:00 +0000</pubDate></item>
<item><title></title><link>https://ex.com/empty</link></item>
</channel></rss>"""


def test_parse_rss():
    items = parse_rss(RSS, "Yahoo Finance")
    assert len(items) == 1
    assert items[0]["summary"] == "Strong quarter"
    assert items[0]["published_at"].hour == 14
    assert parse_rss("not xml", "x") == []


def test_crypto_mentions():
    assert crypto_mentions("Bitcoin ETF inflows surge", "BTC")
    assert crypto_mentions("BTC breaks 120k", "BTC")
    assert crypto_mentions("Solana network upgrade", "SOL")
    assert not crypto_mentions("Ethereum gas fees drop", "BTC")
    assert not crypto_mentions("Console sales soar", "SOL")
