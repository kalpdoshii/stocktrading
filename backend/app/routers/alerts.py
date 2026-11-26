"""
alerts.py — Post-Market Alerts & Daily Digest API
===================================================
GET  /api/alerts          → recent alerts, unread count, and daily market digest
POST /api/alerts/generate → scan predictions & sentiment to create new alerts
POST /api/alerts/read-all → mark all alerts as read
"""

from datetime import datetime, timedelta
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.config import TICKERS
from app.database import get_db
from app.models import AlertNotification, Prediction, SentimentScore, WatchlistItem

router = APIRouter(tags=["Alerts"])


def generate_post_market_alerts(db: Session) -> list[dict]:
    """
    Scan latest predictions & sentiment for watchlist (or top NIFTY) tickers
    and insert deduplicated alerts for signal flips, high-confidence calls, and sentiment spikes.
    """
    watchlist_rows = db.query(WatchlistItem).all()
    target_tickers = [w.ticker for w in watchlist_rows] or TICKERS[:10]

    created_alerts = []
    recent_cutoff = datetime.utcnow() - timedelta(hours=18)

    for t in target_tickers:
        preds = (
            db.query(Prediction)
            .filter(Prediction.ticker == t, Prediction.model_version == "sentiment_v1")
            .order_by(Prediction.date.desc())
            .limit(2)
            .all()
        )
        if preds:
            latest = preds[0]
            conf = float(latest.calibrated_confidence or latest.confidence or 0.0)

            # 1. Signal Flip
            if len(preds) == 2 and preds[0].signal_dir != preds[1].signal_dir and preds[0].signal_dir != "HOLD":
                title = f"{t.replace('.NS', '')}: Signal flipped {preds[1].signal_dir} → {preds[0].signal_dir}"
                exists = (
                    db.query(AlertNotification)
                    .filter(
                        AlertNotification.ticker == t,
                        AlertNotification.alert_type == "SIGNAL_FLIP",
                        AlertNotification.title == title,
                        AlertNotification.created_at >= recent_cutoff,
                    )
                    .first()
                )
                if not exists:
                    alert = AlertNotification(
                        ticker=t,
                        alert_type="SIGNAL_FLIP",
                        title=title,
                        message=f"Model shifted to {preds[0].signal_dir} with {conf:.1%} calibrated confidence on {preds[0].date}.",
                        severity="bullish" if preds[0].signal_dir == "UP" else "bearish",
                    )
                    db.add(alert)
                    created_alerts.append(title)

            # 2. High-confidence directional call
            if latest.signal_dir in ("UP", "DOWN") and conf >= 0.70:
                title = f"{t.replace('.NS', '')}: High-conviction {latest.signal_dir} ({conf:.0%})"
                exists = (
                    db.query(AlertNotification)
                    .filter(
                        AlertNotification.ticker == t,
                        AlertNotification.alert_type == "HIGH_CONFIDENCE",
                        AlertNotification.title == title,
                        AlertNotification.created_at >= recent_cutoff,
                    )
                    .first()
                )
                if not exists:
                    alert = AlertNotification(
                        ticker=t,
                        alert_type="HIGH_CONFIDENCE",
                        title=title,
                        message=f"Strong {latest.signal_dir} conviction detected on {latest.date}.",
                        severity="bullish" if latest.signal_dir == "UP" else "bearish",
                    )
                    db.add(alert)
                    created_alerts.append(title)

        # 3. Sentiment spike
        sent = (
            db.query(SentimentScore)
            .filter(
                SentimentScore.ticker == t,
                SentimentScore.source_type.in_(["combined", "news"]),
            )
            .order_by(SentimentScore.date.desc())
            .first()
        )
        if sent and sent.compound_score is not None and abs(sent.compound_score) >= 0.35:
            direction = "Positive" if sent.compound_score > 0 else "Negative"
            title = f"{t.replace('.NS', '')}: {direction} sentiment spike ({sent.compound_score:+.2f})"
            exists = (
                db.query(AlertNotification)
                .filter(
                    AlertNotification.ticker == t,
                    AlertNotification.alert_type == "SENTIMENT_SPIKE",
                    AlertNotification.title == title,
                    AlertNotification.created_at >= recent_cutoff,
                )
                .first()
            )
            if not exists:
                alert = AlertNotification(
                    ticker=t,
                    alert_type="SENTIMENT_SPIKE",
                    title=title,
                    message=f"FinBERT compound sentiment reached {sent.compound_score:+.3f} on {sent.date}.",
                    severity="bullish" if sent.compound_score > 0 else "bearish",
                )
                db.add(alert)
                created_alerts.append(title)

    if created_alerts:
        db.commit()
    return created_alerts


@router.get("/alerts")
def get_alerts(limit: int = 20, db: Session = Depends(get_db)):
    """Return recent alerts, unread count, and a daily market digest."""
    alerts = (
        db.query(AlertNotification)
        .order_by(AlertNotification.created_at.desc(), AlertNotification.id.desc())
        .limit(max(1, min(limit, 50)))
        .all()
    )
    unread_count = db.query(AlertNotification).filter(AlertNotification.is_read == 0).count()

    # Build lightweight Daily Digest from latest predictions across NIFTY 50
    up_picks, down_picks = [], []
    for t in TICKERS:
        p = (
            db.query(Prediction)
            .filter(Prediction.ticker == t, Prediction.model_version == "sentiment_v1")
            .order_by(Prediction.date.desc())
            .first()
        )
        if not p:
            continue
        conf = float(p.calibrated_confidence or p.confidence or 0.0)
        entry = {"ticker": t, "signal": p.signal_dir, "confidence": round(conf, 4)}
        if p.signal_dir == "UP":
            up_picks.append(entry)
        elif p.signal_dir == "DOWN":
            down_picks.append(entry)

    up_picks.sort(key=lambda x: x["confidence"], reverse=True)
    down_picks.sort(key=lambda x: x["confidence"], reverse=True)

    return {
        "unread_count": unread_count,
        "alerts": [
            {
                "id": a.id,
                "ticker": a.ticker,
                "alert_type": a.alert_type,
                "title": a.title,
                "message": a.message,
                "severity": a.severity,
                "is_read": bool(a.is_read),
                "created_at": str(a.created_at) if a.created_at else None,
            }
            for a in alerts
        ],
        "daily_digest": {
            "top_bullish": up_picks[:3],
            "top_bearish": down_picks[:3],
            "total_up": len(up_picks),
            "total_down": len(down_picks),
        },
    }


@router.post("/alerts/generate")
def trigger_alert_scan(db: Session = Depends(get_db)):
    """Manually scan for new signal flips and sentiment spikes."""
    created = generate_post_market_alerts(db)
    return {"created_count": len(created), "created": created}


@router.post("/alerts/read-all")
def mark_all_alerts_read(db: Session = Depends(get_db)):
    """Mark all alerts as read."""
    db.query(AlertNotification).filter(AlertNotification.is_read == 0).update({"is_read": 1})
    db.commit()
    return {"status": "ok"}
