"""
watchlist.py — Persistent Watchlist API Endpoints
=================================================
GET    /api/watchlist           → list persisted watchlist tickers
POST   /api/watchlist/{ticker}  → add ticker to watchlist
DELETE /api/watchlist/{ticker}  → remove ticker from watchlist
"""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.config import TICKERS
from app.database import get_db
from app.models import WatchlistItem

router = APIRouter(tags=["Watchlist"])

DEFAULT_WATCHLIST = ["RELIANCE.NS", "TCS.NS", "INFY.NS"]


@router.get("/watchlist")
def get_watchlist(db: Session = Depends(get_db)):
    """Return persisted watchlist tickers, seeding defaults on first run."""
    items = db.query(WatchlistItem).order_by(WatchlistItem.added_at.asc(), WatchlistItem.id.asc()).all()
    if not items:
        seeded = [t for t in DEFAULT_WATCHLIST if t in TICKERS]
        for t in seeded:
            db.add(WatchlistItem(ticker=t))
        db.commit()
        return {"tickers": seeded}
    return {"tickers": [item.ticker for item in items]}


@router.post("/watchlist/{ticker}")
def add_to_watchlist(ticker: str, db: Session = Depends(get_db)):
    """Add a ticker to the persisted watchlist."""
    ticker = ticker.upper()
    if ticker not in TICKERS:
        raise HTTPException(status_code=404, detail=f"Ticker '{ticker}' not configured")

    existing = db.query(WatchlistItem).filter(WatchlistItem.ticker == ticker).first()
    if not existing:
        db.add(WatchlistItem(ticker=ticker))
        db.commit()

    items = db.query(WatchlistItem).order_by(WatchlistItem.added_at.asc(), WatchlistItem.id.asc()).all()
    return {"tickers": [item.ticker for item in items]}


@router.delete("/watchlist/{ticker}")
def remove_from_watchlist(ticker: str, db: Session = Depends(get_db)):
    """Remove a ticker from the persisted watchlist."""
    ticker = ticker.upper()
    existing = db.query(WatchlistItem).filter(WatchlistItem.ticker == ticker).first()
    if existing:
        db.delete(existing)
        db.commit()

    items = db.query(WatchlistItem).order_by(WatchlistItem.added_at.asc(), WatchlistItem.id.asc()).all()
    return {"tickers": [item.ticker for item in items]}
