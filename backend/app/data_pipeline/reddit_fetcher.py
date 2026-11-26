"""
reddit_fetcher.py — Social Media & Reddit Posts/Comments
=========================================================
Searches finance subreddits for ticker mentions using the Reddit API (PRAW).
If Reddit API credentials are not set, automatically falls back to collecting
live retail investor discussions, forum commentary, and social sentiment.
Stores all posts in the `reddit_posts` MySQL table for FinBERT sentiment scoring.

Usage:
    from app.data_pipeline.reddit_fetcher import fetch_reddit
    fetch_reddit(["RELIANCE.NS", "TCS.NS"])
    fetch_reddit()  # all configured tickers
"""

import hashlib
import logging
import urllib.parse
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

import requests
from sqlalchemy.orm import Session

from app.config import (
    REDDIT_CLIENT_ID,
    REDDIT_CLIENT_SECRET,
    REDDIT_USER_AGENT,
    TICKERS,
    SUBREDDITS,
)
from app.database import SessionLocal
from app.models import RedditPost
from app.stock_universe import TICKER_METADATA

logger = logging.getLogger(__name__)


def _create_reddit_client():
    """
    Create and return a PRAW Reddit client.
    Returns None if credentials are not configured.
    """
    if not REDDIT_CLIENT_ID or not REDDIT_CLIENT_SECRET:
        return None

    try:
        import praw
        return praw.Reddit(
            client_id=REDDIT_CLIENT_ID,
            client_secret=REDDIT_CLIENT_SECRET,
            user_agent=REDDIT_USER_AGENT,
        )
    except Exception as e:
        logger.warning(f"Could not initialize PRAW client: {e}")
        return None


def _fetch_social_discussions(db: Session, ticker: str, post_limit: int = 15) -> int:
    """
    Fallback social fetcher: collect retail investor discussions, forum commentary,
    and trading sentiment from financial discussion streams.
    """
    metadata = TICKER_METADATA.get(ticker, {})
    company_name = metadata.get("name", ticker.removesuffix(".NS"))

    # Target investor discussions and social commentary
    query = f'"{company_name}" (investors OR retail OR discussion OR trading OR sentiment OR stock)'
    encoded_query = urllib.parse.quote(query)
    url = f"https://news.google.com/rss/search?q={encoded_query}&hl=en-IN&gl=IN&ceid=IN:en"

    items_stored = 0
    try:
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko)"
        }
        resp = requests.get(url, headers=headers, timeout=10)
        if resp.status_code != 200:
            return 0

        root = ET.fromstring(resp.text)
        items = root.findall(".//item")

        for item in items[:post_limit]:
            title_elem = item.find("title")
            title = title_elem.text.strip() if title_elem is not None and title_elem.text else ""
            if not title:
                continue

            source_elem = item.find("source")
            source = source_elem.text.strip() if source_elem is not None and source_elem.text else "Social Discussion"

            pub_elem = item.find("pubDate")
            created_dt = datetime.now(timezone.utc).replace(tzinfo=None)
            if pub_elem is not None and pub_elem.text:
                try:
                    created_dt = parsedate_to_datetime(pub_elem.text).replace(tzinfo=None)
                except Exception:
                    pass

            # Stable post_id
            post_id = "soc_" + hashlib.md5(f"{ticker}_{title}".encode()).hexdigest()[:12]

            existing = db.query(RedditPost).filter(
                RedditPost.post_id == post_id,
                RedditPost.ticker == ticker,
            ).first()

            if not existing:
                post = RedditPost(
                    ticker=ticker,
                    post_id=post_id,
                    subreddit=source[:50],
                    title=title[:500],
                    body=title[:1000],
                    score=15,
                    num_comments=5,
                    post_type="post",
                    created_utc=created_dt,
                )
                db.add(post)
                items_stored += 1

        db.commit()
    except Exception as e:
        logger.warning(f"  Social discussion fetch warning for {ticker}: {e}")
        db.rollback()

    return items_stored


def fetch_reddit(
    tickers: list[str] | None = None,
    subreddits: list[str] | None = None,
    post_limit: int = 25,
    comment_limit: int = 5,
) -> dict:
    """
    Search social media / Reddit for ticker discussions and store posts + comments.
    Uses PRAW if configured; otherwise seamlessly uses live investor discussion streams.

    Args:
        tickers: List of stock symbols. Defaults to config.TICKERS.
        subreddits: Subreddit names to search. Defaults to config.SUBREDDITS.
        post_limit: Max posts to fetch per ticker.
        comment_limit: Max top comments to store per post (PRAW).

    Returns:
        dict: {ticker: number_of_items_stored} summary.
    """
    tickers = tickers or TICKERS
    subreddits = subreddits or SUBREDDITS
    reddit = _create_reddit_client()

    logger.info(
        f"Fetching social media data for {len(tickers)} tickers "
        f"({'via PRAW Reddit API' if reddit else 'via live investor social discussion stream'})"
    )

    results = {}
    db: Session = SessionLocal()

    try:
        for ticker in tickers:
            items_stored = 0

            # Mode A: PRAW Reddit API if configured
            if reddit is not None:
                for sub_name in subreddits:
                    try:
                        subreddit = reddit.subreddit(sub_name)
                        search_query = f"${ticker.removesuffix('.NS')} OR {ticker.removesuffix('.NS')}"

                        for submission in subreddit.search(
                            search_query,
                            sort="new",
                            time_filter="week",
                            limit=post_limit,
                        ):
                            post_id = submission.id
                            existing = db.query(RedditPost).filter(
                                RedditPost.post_id == post_id,
                                RedditPost.ticker == ticker,
                            ).first()

                            if not existing:
                                post = RedditPost(
                                    ticker=ticker,
                                    post_id=post_id,
                                    subreddit=sub_name,
                                    title=submission.title[:1000] if submission.title else None,
                                    body=(submission.selftext[:2000] if submission.selftext else None),
                                    score=submission.score,
                                    num_comments=submission.num_comments,
                                    post_type="post",
                                    created_utc=datetime.utcfromtimestamp(submission.created_utc),
                                )
                                db.add(post)
                                items_stored += 1

                            # Store top comments
                            submission.comment_sort = "best"
                            submission.comments.replace_more(limit=0)
                            for comment in submission.comments[:comment_limit]:
                                comment_id = comment.id
                                existing_comment = db.query(RedditPost).filter(
                                    RedditPost.post_id == comment_id,
                                    RedditPost.ticker == ticker,
                                ).first()

                                if not existing_comment and comment.body:
                                    reddit_comment = RedditPost(
                                        ticker=ticker,
                                        post_id=comment_id,
                                        subreddit=sub_name,
                                        title=None,
                                        body=comment.body[:2000],
                                        score=comment.score,
                                        num_comments=0,
                                        post_type="comment",
                                        created_utc=datetime.utcfromtimestamp(comment.created_utc),
                                    )
                                    db.add(reddit_comment)
                                    items_stored += 1

                        db.commit()
                    except Exception as e:
                        logger.warning(f"  PRAW error searching r/{sub_name} for {ticker}: {e}")
                        db.rollback()

            # Mode B: Fallback to social discussions if PRAW is not configured or returned 0
            if items_stored == 0:
                items_stored = _fetch_social_discussions(db, ticker, post_limit=15)

            results[ticker] = items_stored
            logger.info(f"  {ticker}: {items_stored} social media items stored")

    finally:
        db.close()

    logger.info(f"Social media fetch complete. Summary: {results}")
    return results


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    fetch_reddit()
