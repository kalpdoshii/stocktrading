"""
predictions.py — Prediction & Model Research API Endpoints
===========================================================
GET /api/predict/{ticker}          → latest calibrated prediction with SHAP
GET /api/predict-history/{ticker}  → recent prediction confidence history
GET /api/metrics/compare           → rigorous baseline vs. sentiment comparison
GET /api/ml/experiments            → historical experiment runs
"""

from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.database import get_db
from app.config import TICKERS
from app.models import Prediction, ModelMetric, ExperimentRecord, PriceData

router = APIRouter(tags=["Predictions"])


@router.get("/predict/{ticker}")
def get_prediction(
    ticker: str,
    threshold: float = 0.55,
    model_version: str = "sentiment_v1",
    force_refresh: bool = False,
    db: Session = Depends(get_db),
):
    """
    Get the latest prediction for a ticker.
    Supports probability calibration, low-confidence abstention ('HOLD'), and SHAP attributions.
    """
    ticker = ticker.upper()
    if ticker not in TICKERS:
        raise HTTPException(status_code=404, detail=f"Ticker '{ticker}' not configured")

    if not force_refresh:
        prediction = (
            db.query(Prediction)
            .filter(Prediction.ticker == ticker, Prediction.model_version == model_version)
            .order_by(Prediction.date.desc())
            .first()
        )

        if prediction:
            import json
            features = prediction.features_json
            if isinstance(features, str):
                try:
                    features = json.loads(features)
                except Exception:
                    pass

            shap_vals = prediction.shap_values_json
            if isinstance(shap_vals, str):
                try:
                    shap_vals = json.loads(shap_vals)
                except Exception:
                    pass

            return {
                "ticker": ticker,
                "date": str(prediction.date),
                "signal": prediction.signal_dir,
                "confidence": prediction.confidence,
                "raw_confidence": prediction.raw_confidence or prediction.confidence,
                "calibrated_confidence": prediction.calibrated_confidence or prediction.confidence,
                "is_calibrated": bool(prediction.is_calibrated),
                "model_version": prediction.model_version,
                "confidence_threshold": threshold,
                "top_features": features or [],
                "shap_values": shap_vals or {},
            }

    try:
        from app.ml.predict import predict_ticker
        result = predict_ticker(
            ticker, model_version=model_version, confidence_threshold=threshold, save_to_db=True
        )
        return result
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Could not generate prediction: {str(e)}"
        )


@router.get("/predict-history/{ticker}")
def get_prediction_history(
    ticker: str,
    model_version: str = "sentiment_v1",
    limit: int = 30,
    db: Session = Depends(get_db),
):
    """Return recent prediction signals and confidence values."""
    ticker = ticker.upper()
    if ticker not in TICKERS:
        raise HTTPException(status_code=404, detail=f"Ticker '{ticker}' not configured")

    predictions = (
        db.query(Prediction)
        .filter(
            Prediction.ticker == ticker,
            Prediction.model_version == model_version,
        )
        .order_by(Prediction.date.desc())
        .limit(max(1, min(limit, 100)))
        .all()
    )

    history = [
        {
            "date": str(prediction.date),
            "signal": prediction.signal_dir,
            "confidence": prediction.confidence,
            "raw_confidence": prediction.raw_confidence or prediction.confidence,
            "calibrated_confidence": prediction.calibrated_confidence or prediction.confidence,
            "is_calibrated": bool(prediction.is_calibrated),
        }
        for prediction in reversed(predictions)
    ]

    return {
        "ticker": ticker,
        "model_version": model_version,
        "history": history,
    }


@router.get("/predict-scorecard/{ticker}")
def get_prediction_scorecard(
    ticker: str,
    model_version: str = "sentiment_v1",
    limit: int = 90,
    db: Session = Depends(get_db),
):
    """
    Grade past predictions for a ticker against actual next-trading-day price outcomes.
    Returns hit-rate, UP/DOWN accuracy, current streak, confidence buckets, and recent outcomes.
    """
    ticker = ticker.upper()
    if ticker not in TICKERS:
        raise HTTPException(status_code=404, detail=f"Ticker '{ticker}' not configured")

    predictions = (
        db.query(Prediction)
        .filter(
            Prediction.ticker == ticker,
            Prediction.model_version == model_version,
        )
        .order_by(Prediction.date.desc())
        .limit(max(1, min(limit, 365)))
        .all()
    )

    prices = (
        db.query(PriceData.date, PriceData.close)
        .filter(PriceData.ticker == ticker, PriceData.close.isnot(None))
        .order_by(PriceData.date.asc())
        .all()
    )

    price_dates = [p.date for p in prices]
    price_closes = [float(p.close) for p in prices]

    from bisect import bisect_right

    graded = []
    abstained_count = 0
    for pred in reversed(predictions):
        # Find the close on or before pred.date, and the next trading day's close
        idx = bisect_right(price_dates, pred.date) - 1
        if idx < 0 or idx + 1 >= len(price_dates):
            continue

        base_close = price_closes[idx]
        next_close = price_closes[idx + 1]
        if base_close <= 0:
            continue

        actual_return_pct = ((next_close - base_close) / base_close) * 100.0
        actual_dir = "UP" if next_close > base_close else "DOWN"
        conf = float(pred.calibrated_confidence or pred.confidence or 0.0)

        if pred.signal_dir == "HOLD":
            abstained_count += 1
            is_correct = None
        else:
            is_correct = pred.signal_dir == actual_dir

        graded.append({
            "date": str(pred.date),
            "next_date": str(price_dates[idx + 1]),
            "signal": pred.signal_dir,
            "confidence": round(conf, 4),
            "actual_dir": actual_dir,
            "actual_return_pct": round(actual_return_pct, 2),
            "is_correct": is_correct,
        })

    directional = [g for g in graded if g["is_correct"] is not None]
    correct_count = sum(1 for g in directional if g["is_correct"])
    hit_rate = round((correct_count / len(directional)) * 100.0, 2) if directional else None

    up_preds = [g for g in directional if g["signal"] == "UP"]
    down_preds = [g for g in directional if g["signal"] == "DOWN"]
    up_accuracy = round((sum(1 for g in up_preds if g["is_correct"]) / len(up_preds)) * 100.0, 2) if up_preds else None
    down_accuracy = round((sum(1 for g in down_preds if g["is_correct"]) / len(down_preds)) * 100.0, 2) if down_preds else None

    # Current hit/miss streak on directional predictions
    current_streak = 0
    if directional:
        last_hit = directional[-1]["is_correct"]
        for g in reversed(directional):
            if g["is_correct"] == last_hit:
                current_streak += 1 if last_hit else -1
            else:
                break

    # Confidence buckets
    bucket_defs = [
        ("55–65%", 0.55, 0.65),
        ("65–75%", 0.65, 0.75),
        ("75%+", 0.75, 1.01),
    ]
    confidence_buckets = []
    for label, low, high in bucket_defs:
        in_bucket = [g for g in directional if low <= g["confidence"] < high]
        b_hits = sum(1 for g in in_bucket if g["is_correct"])
        confidence_buckets.append({
            "bucket": label,
            "count": len(in_bucket),
            "hit_rate": round((b_hits / len(in_bucket)) * 100.0, 2) if in_bucket else None,
        })

    return {
        "ticker": ticker,
        "model_version": model_version,
        "total_predictions": len(graded),
        "directional_predictions": len(directional),
        "correct_predictions": correct_count,
        "abstained_count": abstained_count,
        "hit_rate": hit_rate,
        "up_accuracy": up_accuracy,
        "down_accuracy": down_accuracy,
        "current_streak": current_streak,
        "confidence_buckets": confidence_buckets,
        "recent_outcomes": list(reversed(graded[-20:])),
    }


class WhatIfRequest(BaseModel):
    sentiment_delta: float = Field(0.0, ge=-1.0, le=1.0)
    return_delta_pct: float = Field(0.0, ge=-15.0, le=15.0)
    rsi_override: Optional[float] = Field(None, ge=0.0, le=100.0)


@router.post("/predict/{ticker}/what-if")
def run_what_if_simulation(ticker: str, req: WhatIfRequest):
    """Simulate how perturbed sentiment, return, or RSI changes the model prediction."""
    ticker = ticker.upper()
    if ticker not in TICKERS:
        raise HTTPException(status_code=404, detail=f"Ticker '{ticker}' not configured")

    try:
        from app.ml.predict import simulate_what_if
        return simulate_what_if(
            ticker=ticker,
            sentiment_delta=req.sentiment_delta,
            return_delta_pct=req.return_delta_pct,
            rsi_override=req.rsi_override,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"What-if simulation failed: {str(e)}")


@router.get("/metrics/compare")
def compare_metrics(db: Session = Depends(get_db)):
    """
    Get side-by-side comparison of baseline vs sentiment model metrics,
    including majority-class baselines, probability calibration (Brier score),
    class balance, and sample date alignment.
    """
    baseline = (
        db.query(ModelMetric)
        .filter(ModelMetric.model_version == "baseline_v1")
        .order_by(ModelMetric.train_date.desc())
        .first()
    )

    sentiment = (
        db.query(ModelMetric)
        .filter(ModelMetric.model_version == "sentiment_v1")
        .order_by(ModelMetric.train_date.desc())
        .first()
    )

    def _to_dict(m: Optional[ModelMetric]):
        if not m:
            return None
        return {
            "model_version": m.model_version,
            "ticker": m.ticker,
            "accuracy": m.accuracy,
            "precision": m.precision_score,
            "recall": m.recall_score,
            "f1": m.f1_score,
            "roc_auc": m.roc_auc,
            "pr_auc": m.pr_auc,
            "brier_score": m.brier_score,
            "majority_baseline_accuracy": m.majority_baseline_accuracy,
            "simple_baseline_accuracy": m.simple_baseline_accuracy,
            "dataset_period": {
                "start": str(m.dataset_start) if m.dataset_start else None,
                "end": str(m.dataset_end) if m.dataset_end else None,
                "test_start": str(m.test_start) if m.test_start else None,
                "test_end": str(m.test_end) if m.test_end else None,
                "train_samples": m.train_samples,
                "test_samples": m.test_samples,
            },
            "class_balance": m.class_balance_json,
            "calibration": m.calibration_metrics_json,
            "top_shap_features": (m.feature_importances_json or [])[:5],
            "validation_type": m.validation_type,
            "train_date": str(m.train_date) if m.train_date else None,
        }

    base_dict = _to_dict(baseline)
    sent_dict = _to_dict(sentiment)

    deltas = {}
    if base_dict and sent_dict:
        for metric in ["accuracy", "precision", "recall", "f1", "roc_auc", "pr_auc", "brier_score"]:
            b_val = base_dict.get(metric) or 0.0
            s_val = sent_dict.get(metric) or 0.0
            deltas[metric] = round(s_val - b_val, 4)

    return {
        "baseline": base_dict,
        "sentiment": sent_dict,
        "deltas": deltas,
    }


@router.get("/ml/experiments")
def list_experiments(limit: int = 20, db: Session = Depends(get_db)):
    """List historical machine learning experiments and artifact metadata."""
    records = (
        db.query(ExperimentRecord)
        .order_by(ExperimentRecord.created_at.desc())
        .limit(max(1, min(limit, 50)))
        .all()
    )
    items = []
    for r in records:
        items.append({
            "experiment_id": r.experiment_id,
            "model_version": r.model_version,
            "ticker": r.ticker,
            "validation_strategy": r.validation_strategy,
            "metrics": r.metrics_json,
            "baseline_metrics": r.baseline_metrics_json,
            "dataset_start": str(r.dataset_start) if r.dataset_start else None,
            "dataset_end": str(r.dataset_end) if r.dataset_end else None,
            "artifact_path": r.artifact_path,
            "created_at": str(r.created_at) if r.created_at else None,
        })
    return {"count": len(items), "experiments": items}
