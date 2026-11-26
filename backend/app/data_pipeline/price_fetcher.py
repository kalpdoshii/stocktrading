"""
price_fetcher.py — Historical Stock Price Data
================================================
Fetches OHLCV data from Yahoo Finance using yfinance.
Stores results in the `price_data` MySQL table.

Usage:
    from app.data_pipeline.price_fetcher import fetch_prices
    fetch_prices(["AAPL", "GOOGL"])  # fetches for specific tickers
    fetch_prices()                    # fetches for all configured tickers
"""

import logging
from datetime import datetime, timedelta

import pandas as pd
import yfinance as yf
from sqlalchemy import func
from sqlalchemy.dialects.mysql import insert as mysql_insert
from sqlalchemy.orm import Session

from app.config import TICKERS, PRICE_HISTORY_YEARS
from app.database import SessionLocal
from app.models import PriceData

logger = logging.getLogger(__name__)

MARKET_INDEX_TICKERS = ["^NSEI", "^INDIAVIX"]


def fetch_prices(tickers: list[str] | None = None, years: int | None = None) -> dict:
    """
    Fetch historical OHLCV data for each ticker and store in MySQL.

    Args:
        tickers: List of stock symbols. Defaults to config.TICKERS + market indices.
        years: How many years of history to fetch. Defaults to config setting.

    Returns:
        dict: {ticker: number_of_rows_inserted} summary.
    """
    if tickers is None:
        tickers = list(dict.fromkeys([*TICKERS, *MARKET_INDEX_TICKERS]))
    years = years or PRICE_HISTORY_YEARS

    # Calculate date range (end_date + 1 day because yfinance 'end' is exclusive)
    now = datetime.now()
    end_date = now + timedelta(days=1)
    start_date = now - timedelta(days=years * 365)

    logger.info(
        f"Fetching price data for {len(tickers)} tickers "
        f"from {start_date.date()} to {now.date()}"
    )

    results = {}
    db: Session = SessionLocal()

    try:
        for ticker in tickers:
            try:
                # If years was not explicitly specified, check if ticker already has recent data
                ticker_start = start_date
                if years == PRICE_HISTORY_YEARS:
                    latest_date = db.query(func.max(PriceData.date)).filter(PriceData.ticker == ticker).scalar()
                    if latest_date and (now.date() - latest_date).days < 180:
                        ticker_start = datetime.combine(latest_date - timedelta(days=5), datetime.min.time())

                logger.info(f"  Downloading {ticker} from {ticker_start.date()}...")

                # Download OHLCV data from Yahoo Finance
                df = yf.download(
                    ticker,
                    start=ticker_start.strftime("%Y-%m-%d"),
                    end=end_date.strftime("%Y-%m-%d"),
                    progress=False,  # suppress progress bar
                )

                if df.empty:
                    logger.warning(f"  No data returned for {ticker}")
                    results[ticker] = 0
                    continue

                # Flatten multi-level columns if present (yfinance sometimes returns these)
                if isinstance(df.columns, pd.MultiIndex):
                    df.columns = df.columns.get_level_values(0)

                # Reset index to get Date as a column
                df = df.reset_index()

                # Prepare rows for batch insertion
                row_dicts = []
                for _, row in df.iterrows():
                    d = row["Date"].date() if hasattr(row["Date"], "date") else row["Date"]
                    row_dicts.append({
                        "ticker": ticker,
                        "date": d,
                        "open": float(row["Open"]) if pd.notna(row["Open"]) else None,
                        "high": float(row["High"]) if pd.notna(row["High"]) else None,
                        "low": float(row["Low"]) if pd.notna(row["Low"]) else None,
                        "close": float(row["Close"]) if pd.notna(row["Close"]) else None,
                        "adj_close": float(row.get("Adj Close", row["Close"])) if pd.notna(row.get("Adj Close", row["Close"])) else None,
                        "volume": int(row["Volume"]) if pd.notna(row["Volume"]) else None,
                    })

                if row_dicts:
                    stmt = mysql_insert(PriceData).values(row_dicts)
                    stmt = stmt.on_duplicate_key_update(
                        open=stmt.inserted.open,
                        high=stmt.inserted.high,
                        low=stmt.inserted.low,
                        close=stmt.inserted.close,
                        adj_close=stmt.inserted.adj_close,
                        volume=stmt.inserted.volume,
                    )
                    db.execute(stmt)
                    db.commit()

                results[ticker] = len(row_dicts)
                logger.info(f"  {ticker}: {len(row_dicts)} rows stored")

            except Exception as e:
                logger.error(f"  Error fetching {ticker}: {e}")
                db.rollback()
                results[ticker] = 0

    finally:
        db.close()

    logger.info(f"Price fetch complete. Summary: {results}")
    return results


if __name__ == "__main__":
    # Quick test: run directly with `python -m app.data_pipeline.price_fetcher`
    logging.basicConfig(level=logging.INFO)
    fetch_prices()
