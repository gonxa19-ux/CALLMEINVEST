from datetime import datetime, timedelta, timezone


from app.analysis.indicators import pct_change, rsi, sma, volume_ratio  # noqa: E402
from app.analysis.score import compute_score  # noqa: E402

NOW = datetime(2026, 12, 6, 12, tzinfo=timezone.utc)


def test_sma():
    assert sma([1, 2, 3, 4], 2) == 3.5
    assert sma([1], 5) is None


def test_rsi_extremes():
    assert rsi(list(range(1, 30))) == 100.0
    assert rsi(list(range(30, 1, -1))) < 1
    assert rsi([10] * 30) == 50.0


def test_pct_and_volume():
    assert abs(pct_change([100, 110], 1) - 0.10) < 1e-9
    assert volume_ratio([10] * 20 + [30]) == 3.0


def _uptrend(n=220):
    return [100 * (1.003 ** i) for i in range(n)]


def test_bullish_case_gives_buy():
    closes = _uptrend()
    vols = [1e6] * 219 + [2.5e6]
    news = [{"sentiment": 0.8, "impact": "alto", "published_at": NOW - timedelta(hours=2)},
            {"sentiment": 0.6, "impact": "médio", "published_at": NOW - timedelta(hours=10)}]
    act = [{"kind": "insider", "action": "buy", "value_usd": 4_200_000, "ts": NOW - timedelta(days=3)}]
    r = compute_score("NVDA", closes, vols, news, act, now=NOW)
    assert r.score > 35
    assert r.action == "COMPRA"
    assert r.facts["investors_30d"]["buy"] == 1


def test_bearish_case_gives_sell():
    closes = list(reversed(_uptrend()))
    vols = [1e6] * 220
    news = [{"sentiment": -0.9, "impact": "alto", "published_at": NOW - timedelta(hours=1)}]
    act = [{"kind": "congress", "action": "sell", "value_usd": 1_000_000, "ts": NOW - timedelta(days=2)}]
    r = compute_score("XYZ", closes, vols, news, act, now=NOW)
    assert r.score < -30
    assert r.action == "VENDA"


def test_no_data_is_observe():
    r = compute_score("ABC", [], [], [], [], now=NOW)
    assert r.action == "OBSERVAR" and r.confidence == 0


def test_mixed_signals_lower_confidence():
    closes = _uptrend()
    news = [{"sentiment": -0.8, "impact": "alto", "published_at": NOW}]
    act = [{"kind": "insider", "action": "sell", "value_usd": 5e6, "ts": NOW}]
    mixed = compute_score("M", closes, [1e6] * 220, news, act, now=NOW)
    clean = compute_score("C", closes, [1e6] * 220,
                          [{"sentiment": 0.8, "impact": "alto", "published_at": NOW}],
                          [{"kind": "insider", "action": "buy", "value_usd": 5e6, "ts": NOW}], now=NOW)
    assert mixed.confidence < clean.confidence


def test_profile_changes_threshold():
    closes = _uptrend()
    news = [{"sentiment": 0.3, "impact": "baixo", "published_at": NOW}]
    cons = compute_score("P", closes, [1e6] * 220, news, [], profile="conservador", now=NOW)
    aggr = compute_score("P", closes, [1e6] * 220, news, [], profile="agressivo", now=NOW)
    assert cons.score == aggr.score
    order = ["VENDA", "OBSERVAR", "MANTER", "COMPRA"]
    assert order.index(aggr.action) >= order.index(cons.action)
