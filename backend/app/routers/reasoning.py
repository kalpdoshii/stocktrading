"""
reasoning.py — LLM Explanation API Endpoints
================================================
GET /api/explain/{ticker}  → LLM-generated explanation for latest prediction
"""

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.database import get_db
from app.config import TICKERS
from app.models import Prediction, SentimentScore, NewsHeadline

router = APIRouter(tags=["Reasoning"])


@router.get("/explain/{ticker}")
def get_explanation(ticker: str, db: Session = Depends(get_db)):
    """
    Get a plain-English LLM explanation for the latest prediction.

    Gathers context (prediction, headlines, sentiment), builds a
    prompt, and returns the LLM's explanation.
    """
    ticker = ticker.upper()

    if ticker not in TICKERS:
        raise HTTPException(status_code=404, detail=f"Ticker '{ticker}' not configured")

    # Get latest prediction
    prediction = (
        db.query(Prediction)
        .filter(Prediction.ticker == ticker)
        .order_by(Prediction.date.desc())
        .first()
    )

    if not prediction:
        # Try generating a prediction first
        try:
            from app.ml.predict import predict_ticker
            pred_result = predict_ticker(ticker)
        except Exception:
            raise HTTPException(
                status_code=404,
                detail=f"No prediction available for {ticker}. Run the model first."
            )
    else:
        import json
        features = prediction.features_json
        if isinstance(features, str):
            features = json.loads(features)

        pred_result = {
            "ticker": ticker,
            "signal": prediction.signal_dir,
            "confidence": prediction.confidence,
            "top_features": features or [],
            "date": str(prediction.date),
        }

    # Get recent headlines
    headlines_rows = (
        db.query(NewsHeadline)
        .filter(NewsHeadline.ticker == ticker)
        .order_by(NewsHeadline.published_at.desc())
        .limit(5)
        .all()
    )
    headlines = [h.headline for h in headlines_rows if h.headline]

    # Get latest sentiment
    sentiment_row = (
        db.query(SentimentScore)
        .filter(
            SentimentScore.ticker == ticker,
            SentimentScore.source_type == "combined",
        )
        .order_by(SentimentScore.date.desc())
        .first()
    )

    sentiment_data = None
    if sentiment_row:
        sentiment_data = {
            "compound_score": sentiment_row.compound_score,
            "sample_count": sentiment_row.sample_count,
        }

    # Generate explanation via LLM
    try:
        from app.reasoning.llm_client import generate_explanation
        explanation = generate_explanation(pred_result, headlines, sentiment_data)
    except Exception as e:
        explanation = (
            f"Unable to generate explanation: {str(e)}. "
            f"The model predicts {pred_result['signal']} for {ticker} "
            f"with {pred_result['confidence']:.0%} confidence."
        )

    return {
        "ticker": ticker,
        "prediction": pred_result,
        "explanation": explanation,
        "headlines_used": headlines,
        "sentiment": sentiment_data,
    }


class ChatQuestion(BaseModel):
    question: str = Field(..., min_length=2, max_length=500)


@router.post("/explain/{ticker}/chat")
def ask_ai_about_ticker(ticker: str, req: ChatQuestion, db: Session = Depends(get_db)):
    """Answer a user's follow-up question about a ticker using prediction, SHAP, and sentiment context."""
    ticker = ticker.upper()
    if ticker not in TICKERS:
        raise HTTPException(status_code=404, detail=f"Ticker '{ticker}' not configured")

    prediction = (
        db.query(Prediction)
        .filter(Prediction.ticker == ticker)
        .order_by(Prediction.date.desc())
        .first()
    )
    headlines_rows = (
        db.query(NewsHeadline)
        .filter(NewsHeadline.ticker == ticker)
        .order_by(NewsHeadline.published_at.desc())
        .limit(5)
        .all()
    )
    sentiment_row = (
        db.query(SentimentScore)
        .filter(SentimentScore.ticker == ticker, SentimentScore.source_type.in_(["combined", "news"]))
        .order_by(SentimentScore.date.desc())
        .first()
    )

    sig = prediction.signal_dir if prediction else "HOLD"
    conf = float(prediction.calibrated_confidence or prediction.confidence or 0.5) if prediction else 0.5
    sent_score = float(sentiment_row.compound_score) if sentiment_row and sentiment_row.compound_score is not None else 0.0
    headlines = [h.headline for h in headlines_rows if h.headline]

    import json
    top_feats = []
    if prediction and prediction.features_json:
        feats = prediction.features_json
        if isinstance(feats, str):
            try:
                feats = json.loads(feats)
            except Exception:
                feats = []
        if isinstance(feats, list):
            top_feats = [f"{f.get('name')}={f.get('value')}" for f in feats[:5]]

    prompt = (
        f"You are an Indian equity quantitative analyst assistant for {ticker}.\n"
        f"Latest ML Signal: {sig} (calibrated confidence {conf:.1%}).\n"
        f"Latest FinBERT Sentiment: {sent_score:+.3f}.\n"
        f"Top Model Drivers: {', '.join(top_feats) if top_feats else 'N/A'}.\n"
        f"Recent Headlines: {'; '.join(headlines[:3]) if headlines else 'None stored'}.\n\n"
        f"User Question: {req.question}\n"
        f"Answer concisely in 2-4 sentences grounded strictly in the context above, with a brief educational disclaimer."
    )

    try:
        from app.reasoning.llm_client import _call_llm
        answer = _call_llm(prompt)
    except Exception:
        answer = (
            f"For {ticker}, the model currently signals {sig} ({conf:.1%} confidence) "
            f"with FinBERT sentiment at {sent_score:+.3f}. "
            f"Key drivers include {', '.join(top_feats[:3]) if top_feats else 'technical momentum'}. "
            "Note: This is an AI-assisted analysis for educational purposes, not financial advice."
        )

    return {
        "ticker": ticker,
        "question": req.question,
        "answer": answer,
    }
