"""Tests for newly added features: NSE calendar, watchlist, scorecard, compare, market context."""

from datetime import date, datetime
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.market_calendar import (
    get_last_nse_trading_day,
    get_next_nse_trading_day,
    is_nse_trading_day,
)


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def test_nse_holiday_calendar():
    """Verify NSE holidays and weekends are skipped properly."""
    # Republic Day 2026 (Monday) is an NSE holiday
    assert not is_nse_trading_day(date(2026, 1, 26))
    # Tuesday Jan 27, 2026 is a trading day
    assert is_nse_trading_day(date(2026, 1, 27))
    assert get_next_nse_trading_day(date(2026, 1, 24)) == date(2026, 1, 27)
    # On Republic Day at 17:00, last trading day should be Friday Jan 23, 2026
    assert get_last_nse_trading_day(datetime(2026, 1, 26, 17, 0)) == date(2026, 1, 23)


def test_watchlist_persistence_endpoints(client):
    """Verify watchlist GET/POST/DELETE round-trip."""
    res = client.get("/api/watchlist")
    assert res.status_code == 200
    assert isinstance(res.json()["tickers"], list)

    add_res = client.post("/api/watchlist/TCS.NS")
    assert add_res.status_code == 200
    assert "TCS.NS" in add_res.json()["tickers"]

    del_res = client.delete("/api/watchlist/WIPRO.NS")
    assert del_res.status_code == 200
    assert "WIPRO.NS" not in del_res.json()["tickers"]


def test_prediction_scorecard_endpoint(client):
    """Verify prediction scorecard returns expected structure."""
    res = client.get("/api/predict-scorecard/RELIANCE.NS")
    assert res.status_code == 200
    data = res.json()
    assert data["ticker"] == "RELIANCE.NS"
    assert "hit_rate" in data
    assert "confidence_buckets" in data
    assert "recent_outcomes" in data


def test_compare_tickers_endpoint(client):
    """Verify side-by-side comparison endpoint returns aligned series and summary."""
    res = client.get("/api/compare?tickers=RELIANCE.NS,TCS.NS&days=60")
    assert res.status_code == 200
    data = res.json()
    assert data["tickers"] == ["RELIANCE.NS", "TCS.NS"]
    assert isinstance(data["series"], list)
    assert len(data["summary"]) == 2


def test_screener_endpoint(client):
    """Verify NIFTY 50 screener & sector heatmap endpoint."""
    res = client.get("/api/screener")
    assert res.status_code == 200
    data = res.json()
    assert data["count"] >= 50
    assert isinstance(data["stocks"], list)
    assert isinstance(data["sector_heatmap"], list)


def test_paper_portfolio_endpoints(client):
    """Verify paper trading portfolio, trade execution, and reset."""
    reset_res = client.post("/api/portfolio/reset")
    assert reset_res.status_code == 200
    assert reset_res.json()["cash_balance"] == 1_000_000.0

    buy_res = client.post(
        "/api/portfolio/trade",
        json={"ticker": "RELIANCE.NS", "side": "BUY", "quantity": 1},
    )
    assert buy_res.status_code == 200
    assert len(buy_res.json()["holdings"]) == 1

    # Clean reset after test
    client.post("/api/portfolio/reset")


def test_alerts_and_digest_endpoints(client):
    """Verify alerts scan and daily digest endpoints."""
    gen_res = client.post("/api/alerts/generate")
    assert gen_res.status_code == 200
    res = client.get("/api/alerts")
    assert res.status_code == 200
    data = res.json()
    assert "daily_digest" in data
    assert "alerts" in data


def test_what_if_and_ai_chat_endpoints(client):
    """Verify What-If simulation and AI analyst chat endpoints."""
    sim_res = client.post(
        "/api/predict/RELIANCE.NS/what-if",
        json={"sentiment_delta": 0.2, "return_delta_pct": 1.5},
    )
    assert sim_res.status_code == 200
    sim = sim_res.json()
    assert sim["simulated_signal"] in ("UP", "DOWN", "HOLD")
    assert "prob_up_delta" in sim

    chat_res = client.post(
        "/api/explain/RELIANCE.NS/chat",
        json={"question": "Why this signal?"},
    )
    assert chat_res.status_code == 200
    assert len(chat_res.json()["answer"]) > 10
