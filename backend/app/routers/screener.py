"""
screener.py — NIFTY 50 Signal Screener & Sector Heatmap API
============================================================
GET /api/screener → filterable NIFTY 50 screener + sector-level heatmap
"""

from typing import Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.config import TICKERS
from app.database import get_db
from app.models import PriceData, Prediction, SentimentScore, StockMetadata
from app.stock_universe import TICKER_METADATA

router = APIRouter(tags=["Screener"])


@router.get("/screener")
def get_screener(
    sector: Optional[str] = Query(None),
    signal: Optional[str] = Query(None),
    min_confidence: float = Query(0.0, ge=0.0, le=1.0),
    db: Session = Depends(get_db),
):
    """
    Return all configured NIFTY 50 tickers with latest price, daily change %,
    calibrated AI signal/confidence, and latest sentiment, plus a sector heatmap.
    """
    rows = []
    sector_buckets: dict[str, dict] = {}

    for t in TICKERS:
        prices = (
            db.query(PriceData.date, PriceData.close, PriceData.volume)
            .filter(PriceData.ticker == t, PriceData.close.isnot(None))
            .order_by(PriceData.date.desc())
            .limit(2)
            .all()
        )
        latest_close = float(prices[0].close) if prices else None
        prev_close = float(prices[1].close) if len(prices) > 1 else None
        daily_change_pct = (
            round(((latest_close - prev_close) / prev_close) * 100.0, 2)
            if latest_close is not None and prev_close and prev_close > 0
            else None
        )

        pred = (
            db.query(Prediction)
            .filter(Prediction.ticker == t, Prediction.model_version == "sentiment_v1")
            .order_by(Prediction.date.desc())
            .first()
        )
        pred_signal = pred.signal_dir if pred else "HOLD"
        pred_conf = (
            round(float(pred.calibrated_confidence or pred.confidence), 4)
            if pred and (pred.calibrated_confidence or pred.confidence) is not None
            else None
        )

        sent = (
            db.query(SentimentScore)
            .filter(
                SentimentScore.ticker == t,
                SentimentScore.source_type.in_(["combined", "news"]),
            )
            .order_by(SentimentScore.date.desc())
            .first()
        )
        sentiment_score = round(float(sent.compound_score), 4) if sent and sent.compound_score is not None else None

        meta = db.get(StockMetadata, t)
        fallback = TICKER_METADATA.get(t, {})
        sec_name = (meta.sector if meta else None) or fallback.get("sector") or "Other"
        comp_name = (meta.name if meta else None) or fallback.get("name") or t

        # Aggregate sector heatmap before applying user filters
        sb = sector_buckets.setdefault(
            sec_name,
            {
                "sector": sec_name,
                "count": 0,
                "returns": [],
                "sentiments": [],
                "up_count": 0,
                "down_count": 0,
                "hold_count": 0,
            },
        )
        sb["count"] += 1
        if daily_change_pct is not None:
            sb["returns"].append(daily_change_pct)
        if sentiment_score is not None:
            sb["sentiments"].append(sentiment_score)
        if pred_signal == "UP":
            sb["up_count"] += 1
        elif pred_signal == "DOWN":
            sb["down_count"] += 1
        else:
            sb["hold_count"] += 1

        # Apply optional filters
        if sector and sec_name.lower() != sector.strip().lower():
            continue
        if signal and pred_signal != signal.strip().upper():
            continue
        if min_confidence > 0 and (pred_conf is None or pred_conf < min_confidence):
            continue

        rows.append({
            "ticker": t,
            "name": comp_name,
            "sector": sec_name,
            "close": round(latest_close, 2) if latest_close is not None else None,
            "daily_change_pct": daily_change_pct,
            "signal": pred_signal,
            "confidence": pred_conf,
            "sentiment": sentiment_score,
            "date": str(prices[0].date) if prices else None,
        })

    sector_heatmap = []
    for sec_name, sb in sorted(sector_buckets.items()):
        avg_ret = round(sum(sb["returns"]) / len(sb["returns"]), 2) if sb["returns"] else None
        avg_sent = round(sum(sb["sentiments"]) / len(sb["sentiments"]), 4) if sb["sentiments"] else None
        sector_heatmap.append({
            "sector": sec_name,
            "count": sb["count"],
            "avg_return_pct": avg_ret,
            "avg_sentiment": avg_sent,
            "up_count": sb["up_count"],
            "down_count": sb["down_count"],
            "hold_count": sb["hold_count"],
        })

    return {
        "count": len(rows),
        "stocks": rows,
        "sector_heatmap": sector_heatmap,
    }
