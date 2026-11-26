"""
portfolio.py — Paper Trading / Virtual Portfolio Simulator API
===============================================================
GET  /api/portfolio              → account summary, open positions, unrealized P&L, trades
POST /api/portfolio/trade        → execute simulated BUY or SELL order at latest close
POST /api/portfolio/auto-execute → auto-trade high-confidence AI signals on watchlist
POST /api/portfolio/reset        → reset virtual portfolio to ₹10,00,000
"""

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.config import TICKERS
from app.database import get_db
from app.models import (
    PaperAccount,
    PaperPosition,
    PaperTrade,
    Prediction,
    PriceData,
    WatchlistItem,
)

router = APIRouter(tags=["Portfolio"])
DEFAULT_INITIAL_CAPITAL = 1_000_000.0


class TradeRequest(BaseModel):
    ticker: str
    side: str = Field(..., pattern="^(BUY|SELL|buy|sell)$")
    quantity: int = Field(..., ge=1, le=100_000)


def _get_or_create_account(db: Session) -> PaperAccount:
    acc = db.query(PaperAccount).first()
    if not acc:
        acc = PaperAccount(
            cash_balance=DEFAULT_INITIAL_CAPITAL,
            initial_capital=DEFAULT_INITIAL_CAPITAL,
        )
        db.add(acc)
        db.commit()
        db.refresh(acc)
    return acc


def _get_latest_close(db: Session, ticker: str) -> float:
    row = (
        db.query(PriceData.close)
        .filter(PriceData.ticker == ticker, PriceData.close.isnot(None))
        .order_by(PriceData.date.desc())
        .first()
    )
    if not row or row.close is None:
        raise HTTPException(status_code=404, detail=f"No price data available for {ticker}")
    return float(row.close)


def _execute_trade(db: Session, account: PaperAccount, ticker: str, side: str, quantity: int, signal_label: str | None = None):
    price = _get_latest_close(db, ticker)
    total_value = round(price * quantity, 2)
    side = side.upper()

    pos = db.query(PaperPosition).filter(PaperPosition.ticker == ticker).first()

    if side == "BUY":
        if account.cash_balance < total_value:
            raise HTTPException(
                status_code=400,
                detail=f"Insufficient cash (₹{account.cash_balance:,.2f}) for ₹{total_value:,.2f} order",
            )
        account.cash_balance = round(account.cash_balance - total_value, 2)
        if pos:
            new_qty = pos.quantity + quantity
            pos.avg_price = round(((pos.avg_price * pos.quantity) + total_value) / new_qty, 2)
            pos.quantity = new_qty
        else:
            pos = PaperPosition(ticker=ticker, quantity=quantity, avg_price=round(price, 2))
            db.add(pos)
    else:  # SELL
        if not pos or pos.quantity < quantity:
            held = pos.quantity if pos else 0
            raise HTTPException(
                status_code=400,
                detail=f"Insufficient shares of {ticker}: held {held}, tried to sell {quantity}",
            )
        account.cash_balance = round(account.cash_balance + total_value, 2)
        pos.quantity -= quantity
        if pos.quantity == 0:
            db.delete(pos)

    trade = PaperTrade(
        ticker=ticker,
        side=side,
        quantity=quantity,
        price=round(price, 2),
        total_value=total_value,
        signal_at_trade=signal_label,
    )
    db.add(trade)
    db.commit()
    return trade


def _build_portfolio_response(db: Session) -> dict:
    account = _get_or_create_account(db)
    positions = db.query(PaperPosition).order_by(PaperPosition.ticker.asc()).all()
    trades = db.query(PaperTrade).order_by(PaperTrade.created_at.desc(), PaperTrade.id.desc()).limit(25).all()

    holdings = []
    invested_value = 0.0
    total_cost_basis = 0.0

    for p in positions:
        try:
            current_price = _get_latest_close(db, p.ticker)
        except HTTPException:
            current_price = p.avg_price

        market_val = round(current_price * p.quantity, 2)
        cost_basis = round(p.avg_price * p.quantity, 2)
        unrealized_pnl = round(market_val - cost_basis, 2)
        unrealized_pct = round((unrealized_pnl / cost_basis) * 100.0, 2) if cost_basis > 0 else 0.0

        invested_value += market_val
        total_cost_basis += cost_basis
        holdings.append({
            "ticker": p.ticker,
            "quantity": p.quantity,
            "avg_price": round(p.avg_price, 2),
            "current_price": round(current_price, 2),
            "market_value": market_val,
            "unrealized_pnl": unrealized_pnl,
            "unrealized_pnl_pct": unrealized_pct,
        })

    total_value = round(account.cash_balance + invested_value, 2)
    total_pnl = round(total_value - account.initial_capital, 2)
    total_return_pct = round((total_pnl / account.initial_capital) * 100.0, 2) if account.initial_capital > 0 else 0.0

    return {
        "cash_balance": round(account.cash_balance, 2),
        "initial_capital": round(account.initial_capital, 2),
        "invested_value": round(invested_value, 2),
        "total_value": total_value,
        "total_pnl": total_pnl,
        "total_return_pct": total_return_pct,
        "holdings": holdings,
        "trades": [
            {
                "id": t.id,
                "ticker": t.ticker,
                "side": t.side,
                "quantity": t.quantity,
                "price": round(t.price, 2),
                "total_value": round(t.total_value, 2),
                "signal_at_trade": t.signal_at_trade,
                "created_at": str(t.created_at) if t.created_at else None,
            }
            for t in trades
        ],
    }


@router.get("/portfolio")
def get_portfolio(db: Session = Depends(get_db)):
    """Return virtual paper-trading account, holdings, and recent trades."""
    return _build_portfolio_response(db)


@router.post("/portfolio/trade")
def place_paper_trade(req: TradeRequest, db: Session = Depends(get_db)):
    """Execute a simulated BUY or SELL order at the latest stored close price."""
    ticker = req.ticker.upper()
    if ticker not in TICKERS:
        raise HTTPException(status_code=404, detail=f"Ticker '{ticker}' not configured")

    account = _get_or_create_account(db)
    latest_pred = (
        db.query(Prediction)
        .filter(Prediction.ticker == ticker, Prediction.model_version == "sentiment_v1")
        .order_by(Prediction.date.desc())
        .first()
    )
    _execute_trade(
        db,
        account,
        ticker,
        req.side,
        req.quantity,
        signal_label=latest_pred.signal_dir if latest_pred else None,
    )
    return _build_portfolio_response(db)


@router.post("/portfolio/auto-execute")
def auto_execute_ai_signals(min_confidence: float = 0.62, db: Session = Depends(get_db)):
    """
    Auto-execute small simulated trades on watchlist tickers with strong AI signals
    (BUY 5 shares on UP, SELL held shares on DOWN).
    """
    account = _get_or_create_account(db)
    watchlist_rows = db.query(WatchlistItem).all()
    target_tickers = [w.ticker for w in watchlist_rows] or ["RELIANCE.NS", "TCS.NS", "INFY.NS"]

    executed = []
    for t in target_tickers:
        pred = (
            db.query(Prediction)
            .filter(Prediction.ticker == t, Prediction.model_version == "sentiment_v1")
            .order_by(Prediction.date.desc())
            .first()
        )
        if not pred:
            continue
        conf = float(pred.calibrated_confidence or pred.confidence or 0.0)
        if conf < min_confidence or pred.signal_dir == "HOLD":
            continue

        try:
            if pred.signal_dir == "UP":
                _execute_trade(db, account, t, "BUY", 5, signal_label=f"UP ({conf:.0%})")
                executed.append({"ticker": t, "side": "BUY", "quantity": 5})
            elif pred.signal_dir == "DOWN":
                pos = db.query(PaperPosition).filter(PaperPosition.ticker == t).first()
                if pos and pos.quantity > 0:
                    qty = min(pos.quantity, 5)
                    _execute_trade(db, account, t, "SELL", qty, signal_label=f"DOWN ({conf:.0%})")
                    executed.append({"ticker": t, "side": "SELL", "quantity": qty})
        except HTTPException:
            continue

    resp = _build_portfolio_response(db)
    resp["executed_orders"] = executed
    return resp


@router.post("/portfolio/reset")
def reset_portfolio(db: Session = Depends(get_db)):
    """Reset the paper-trading account back to ₹10,00,000."""
    db.query(PaperPosition).delete()
    db.query(PaperTrade).delete()
    account = _get_or_create_account(db)
    account.cash_balance = DEFAULT_INITIAL_CAPITAL
    account.initial_capital = DEFAULT_INITIAL_CAPITAL
    db.commit()
    return _build_portfolio_response(db)
