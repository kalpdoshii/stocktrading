"""
sentiment.py — Sentiment API Endpoints
==========================================
GET /api/sentiment/{ticker}  → latest sentiment scores for a ticker
"""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.config import TICKERS
from app.models import SentimentScore

router = APIRouter(tags=["Sentiment"])


@router.get("/sentiment/{ticker}")
def get_sentiment(ticker: str, days: int = 30, db: Session = Depends(get_db)):
    """
    Get sentiment data for a ticker.

    Returns the latest combined sentiment score and a history
    of daily scores for the chart.

    Args:
        ticker: Stock symbol
        days: How many days of history to return (default 30)
    """
    ticker = ticker.upper()

    if ticker not in TICKERS:
        raise HTTPException(status_code=404, detail=f"Ticker '{ticker}' not configured")

    # Get latest combined sentiment
    latest = (
        db.query(SentimentScore)
        .filter(
            SentimentScore.ticker == ticker,
            SentimentScore.source_type == "combined",
        )
        .order_by(SentimentScore.date.desc())
        .first()
    )

    # Get sentiment history
    history = (
        db.query(SentimentScore)
        .filter(
            SentimentScore.ticker == ticker,
            SentimentScore.source_type == "combined",
        )
        .order_by(SentimentScore.date.desc())
        .limit(days)
        .all()
    )

    latest_data = None
    if latest:
        latest_data = {
            "date": str(latest.date),
            "compound_score": latest.compound_score,
            "positive_score": latest.positive_score,
            "negative_score": latest.negative_score,
            "neutral_score": latest.neutral_score,
            "sample_count": latest.sample_count,
            "interpretation": _interpret_sentiment(latest.compound_score),
        }

    history_data = [{
        "date": str(s.date),
        "compound_score": s.compound_score,
        "positive_score": s.positive_score,
        "negative_score": s.negative_score,
        "neutral_score": s.neutral_score if s.neutral_score is not None else round(max(0.0, 1.0 - (s.positive_score or 0) - (s.negative_score or 0)), 4),
        "sample_count": s.sample_count,
    } for s in reversed(history)]  # reverse to get chronological order

    # Latest news sentiment
    latest_news = (
        db.query(SentimentScore)
        .filter(SentimentScore.ticker == ticker, SentimentScore.source_type == "news")
        .order_by(SentimentScore.date.desc())
        .first()
    )
    # Latest reddit sentiment
    latest_reddit = (
        db.query(SentimentScore)
        .filter(SentimentScore.ticker == ticker, SentimentScore.source_type == "reddit")
        .order_by(SentimentScore.date.desc())
        .first()
    )
    # Price momentum from latest 2 price rows
    from app.models import PriceData, Prediction
    recent_prices = (
        db.query(PriceData)
        .filter(PriceData.ticker == ticker)
        .order_by(PriceData.date.desc())
        .limit(2)
        .all()
    )
    momentum_pct = None
    if len(recent_prices) == 2 and recent_prices[0].close and recent_prices[1].close:
        c1 = float(recent_prices[0].close)
        c0 = float(recent_prices[1].close)
        momentum_pct = round(((c1 / c0) - 1) * 100, 2)

    # Latest prediction for ticker
    latest_pred = (
        db.query(Prediction)
        .filter(Prediction.ticker == ticker)
        .order_by(Prediction.date.desc())
        .first()
    )
    pred_signal = latest_pred.signal_dir if latest_pred else "HOLD"
    pred_conf = round(float(latest_pred.confidence) * 100) if latest_pred and latest_pred.confidence else 55

    breakdown = {
        "news": {
            "score": round(latest_news.compound_score, 3) if latest_news and latest_news.compound_score is not None else (round(latest.compound_score, 3) if latest else 0.0),
            "interpretation": _interpret_sentiment(latest_news.compound_score) if latest_news else (latest_data["interpretation"] if latest_data else "Neutral"),
        },
        "prediction": {
            "signal": pred_signal,
            "confidence": pred_conf,
            "interpretation": "Bullish Conviction" if pred_signal == "UP" else "Bearish Conviction" if pred_signal == "DOWN" else "Neutral Conviction",
        },
        "social": {
            "score": round(latest_reddit.compound_score, 3) if latest_reddit and latest_reddit.compound_score is not None else None,
            "interpretation": _interpret_sentiment(latest_reddit.compound_score) if latest_reddit else "No data",
        },
        "momentum": {
            "change_pct": momentum_pct,
            "interpretation": "Positive" if (momentum_pct and momentum_pct > 0) else "Negative" if (momentum_pct and momentum_pct < 0) else "Neutral",
        },
    }

    return {
        "ticker": ticker,
        "latest": latest_data,
        "history": history_data,
        "breakdown": breakdown,
    }


def _interpret_sentiment(score: float | None) -> str:
    """Convert compound score to a human-readable interpretation."""
    if score is None:
        return "No data"
    if score > 0.3:
        return "Strongly Positive"
    elif score > 0.1:
        return "Mildly Positive"
    elif score > -0.1:
        return "Neutral"
    elif score > -0.3:
        return "Mildly Negative"
    else:
        return "Strongly Negative"
