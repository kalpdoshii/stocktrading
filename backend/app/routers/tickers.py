"""
tickers.py — Ticker and Price Data API Endpoints
====================================================
GET /api/tickers         → list of available tickers
GET /api/price/{ticker}  → OHLCV data + indicators for a ticker
"""

from datetime import timedelta
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.database import get_db
from app.models import PriceData, StockMetadata, Prediction, SentimentScore
from app.config import TICKERS
from app.features.technical import compute_indicators
from app.stock_universe import TICKER_METADATA

import pandas as pd

router = APIRouter(tags=["Tickers"])


@router.get("/tickers")
def list_tickers(db: Session = Depends(get_db)):
    """Return list of configured tickers with data availability info."""
    ticker_info = []
    for ticker in TICKERS:
        # Get date range and count from DB
        stats = db.query(
            func.count(PriceData.id),
            func.min(PriceData.date),
            func.max(PriceData.date),
        ).filter(PriceData.ticker == ticker).first()

        count, min_date, max_date = stats
        metadata = db.get(StockMetadata, ticker)
        ticker_info.append({
            "ticker": ticker,
            "name": metadata.name if metadata else ticker,
            "sector": metadata.sector if metadata else None,
            "index": metadata.index_name if metadata else None,
            "exchange": metadata.exchange if metadata else None,
            "currency": metadata.currency if metadata else None,
            "is_active": bool(metadata.is_active) if metadata else False,
            "status": "available" if count else "unavailable",
            "data_points": count,
            "start_date": str(min_date) if min_date else None,
            "end_date": str(max_date) if max_date else None,
        })

    return {"tickers": ticker_info}


@router.get("/price/{ticker}")
def get_price_data(
    ticker: str,
    limit: int = 365,
    db: Session = Depends(get_db),
):
    """
    Get OHLCV price data with technical indicators for a ticker.

    Args:
        ticker: Stock symbol (e.g. AAPL)
        limit: Max number of data points to return (default 365)
    """
    ticker = ticker.upper()

    if ticker not in TICKERS:
        raise HTTPException(status_code=404, detail=f"Ticker '{ticker}' not configured")

    rows = (
        db.query(PriceData)
        .filter(PriceData.ticker == ticker)
        .order_by(PriceData.date.desc())
        .limit(limit)
        .all()
    )

    if not rows:
        raise HTTPException(status_code=404, detail=f"No price data for {ticker}")

    # Convert to DataFrame for indicator computation
    data = [{
        "date": r.date,
        "open": float(r.open) if r.open else None,
        "high": float(r.high) if r.high else None,
        "low": float(r.low) if r.low else None,
        "close": float(r.close) if r.close else None,
        "adj_close": float(r.adj_close) if r.adj_close else None,
        "volume": int(r.volume) if r.volume else None,
    } for r in rows]

    df = pd.DataFrame(data).sort_values("date")

    # Compute indicators
    df = compute_indicators(df)

    # Convert back to list of dicts, replacing NaN with None
    result = df.astype(object).where(pd.notna(df), None).to_dict(orient="records")

    # Convert dates to strings for JSON serialization
    for r in result:
        r["date"] = str(r["date"])

    return {"ticker": ticker, "data": result, "count": len(result)}


@router.get("/compare")
def compare_tickers(
    tickers: str = Query(..., description="Comma-separated list of 2 to 4 tickers"),
    days: int = Query(90, ge=7, le=365),
    db: Session = Depends(get_db),
):
    """
    Compare 2-4 tickers side-by-side:
      - Normalized Base-100 close price series aligned by date
      - Period return %, latest close, RSI-14, latest prediction, and 30d avg sentiment
    """
    requested = [t.strip().upper() for t in tickers.split(",") if t.strip()]
    requested = list(dict.fromkeys(requested))[:4]
    if len(requested) < 2:
        raise HTTPException(status_code=400, detail="Provide at least 2 tickers to compare")

    for t in requested:
        if t not in TICKERS:
            raise HTTPException(status_code=404, detail=f"Ticker '{t}' not configured")

    date_series_map: dict[str, dict[str, float]] = {}
    summary = []

    for t in requested:
        rows = (
            db.query(PriceData)
            .filter(PriceData.ticker == t, PriceData.close.isnot(None))
            .order_by(PriceData.date.desc())
            .limit(days)
            .all()
        )
        rows = list(reversed(rows))

        latest_close = None
        period_return_pct = None
        rsi_14 = None

        if rows:
            df = pd.DataFrame([{
                "date": r.date,
                "open": float(r.open or r.close),
                "high": float(r.high or r.close),
                "low": float(r.low or r.close),
                "close": float(r.close),
                "adj_close": float(r.adj_close or r.close),
                "volume": int(r.volume or 0),
            } for r in rows])
            df = compute_indicators(df)

            base_close = float(df.iloc[0]["close"])
            latest_close = float(df.iloc[-1]["close"])
            if base_close > 0:
                period_return_pct = round(((latest_close - base_close) / base_close) * 100.0, 2)
                for _, row in df.iterrows():
                    d_str = str(row["date"])
                    date_series_map.setdefault(d_str, {"date": d_str})[t] = round(
                        (float(row["close"]) / base_close) * 100.0, 2
                    )

            last_rsi = df.iloc[-1].get("rsi_14")
            if pd.notna(last_rsi):
                rsi_14 = round(float(last_rsi), 2)

        latest_pred = (
            db.query(Prediction)
            .filter(Prediction.ticker == t, Prediction.model_version == "sentiment_v1")
            .order_by(Prediction.date.desc())
            .first()
        )

        # 30-day average combined/news sentiment
        latest_date = rows[-1].date if rows else None
        avg_sentiment = None
        if latest_date:
            cutoff = latest_date - timedelta(days=30)
            sent_avg = (
                db.query(func.avg(SentimentScore.compound_score))
                .filter(
                    SentimentScore.ticker == t,
                    SentimentScore.date >= cutoff,
                    SentimentScore.source_type.in_(["combined", "news"]),
                )
                .scalar()
            )
            if sent_avg is not None:
                avg_sentiment = round(float(sent_avg), 4)

        meta = db.get(StockMetadata, t)
        fallback_meta = TICKER_METADATA.get(t, {})
        summary.append({
            "ticker": t,
            "name": meta.name if meta else fallback_meta.get("name", t),
            "sector": meta.sector if meta else fallback_meta.get("sector"),
            "latest_close": round(latest_close, 2) if latest_close is not None else None,
            "period_return_pct": period_return_pct,
            "signal": latest_pred.signal_dir if latest_pred else None,
            "confidence": round(float(latest_pred.calibrated_confidence or latest_pred.confidence), 4)
            if latest_pred and (latest_pred.calibrated_confidence or latest_pred.confidence) is not None
            else None,
            "avg_sentiment": avg_sentiment,
            "rsi_14": rsi_14,
        })

    aligned_series = [date_series_map[d] for d in sorted(date_series_map.keys())]
    return {
        "tickers": requested,
        "days": days,
        "series": aligned_series,
        "summary": summary,
    }


class AddTickerRequest(BaseModel):
    ticker: str = Field(..., min_length=2, max_length=20)
    name: Optional[str] = None
    sector: Optional[str] = None


@router.post("/tickers/add")
def add_custom_ticker(req: AddTickerRequest, db: Session = Depends(get_db)):
    """
    Dynamically add any NSE/BSE ticker (auto-appends .NS if no exchange suffix),
    fetch its historical price data, persist metadata, and generate an initial prediction.
    """
    symbol = req.ticker.strip().upper()
    if "." not in symbol and not symbol.startswith("^"):
        symbol = f"{symbol}.NS"

    if symbol not in TICKERS:
        from app.data_pipeline.price_fetcher import fetch_prices
        res = fetch_prices([symbol])
        if res.get(symbol, 0) == 0:
            count = db.query(func.count(PriceData.id)).filter(PriceData.ticker == symbol).scalar()
            if not count:
                raise HTTPException(
                    status_code=404,
                    detail=f"Could not find market price data for '{symbol}' on Yahoo Finance.",
                )

        meta = db.get(StockMetadata, symbol)
        if not meta:
            meta = StockMetadata(
                ticker=symbol,
                name=(req.name or symbol.replace(".NS", "").replace(".BO", "")),
                sector=(req.sector or "Custom"),
                index_name="CUSTOM",
                exchange="BSE" if symbol.endswith(".BO") else "NSE",
                currency="INR",
                is_active=1,
            )
            db.add(meta)
            db.commit()

        TICKERS.append(symbol)

        try:
            from app.ml.predict import predict_ticker
            predict_ticker(symbol, save_to_db=True)
        except Exception:
            pass

    return {
        "status": "ok",
        "ticker": symbol,
        "total_tickers": len(TICKERS),
    }
