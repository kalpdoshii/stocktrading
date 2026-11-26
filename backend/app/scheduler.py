"""Simple weekday scheduler for the Indian market refresh."""

import logging
from datetime import datetime, timedelta
from threading import Event, Thread
from zoneinfo import ZoneInfo

from app.config import (
    AUTO_REFRESH_ENABLED,
    AUTO_REFRESH_HOUR,
    AUTO_REFRESH_MINUTE,
    AUTO_REFRESH_TIMEZONE,
)
from app.market_calendar import (
    get_last_nse_trading_day,
    get_next_nse_trading_day,
    is_nse_trading_day,
)
from app.routers.operations import _run_refresh, _refresh_state

logger = logging.getLogger(__name__)
_stop_event = Event()
_scheduler_thread = None


def _seconds_until_next_run() -> float:
    timezone = ZoneInfo(AUTO_REFRESH_TIMEZONE)
    now = datetime.now(timezone)
    target = now.replace(
        hour=AUTO_REFRESH_HOUR,
        minute=AUTO_REFRESH_MINUTE,
        second=0,
        microsecond=0,
    )
    if target <= now or not is_nse_trading_day(target.date()):
        next_day = get_next_nse_trading_day(now.date() + timedelta(days=1) if target <= now else now.date())
        target = target.replace(year=next_day.year, month=next_day.month, day=next_day.day)
    return max(1.0, (target - now).total_seconds())


def _get_last_market_day(now: datetime):
    """Calculate the most recent date on which the Indian stock market has closed."""
    return get_last_nse_trading_day(now, market_close_hour=AUTO_REFRESH_HOUR)


def _check_and_run_initial_refresh() -> None:
    """Check on startup if market has completed a trading day and latest price data is missing."""
    try:
        from app.database import SessionLocal
        from app.models import PriceData
        from sqlalchemy import func

        db = SessionLocal()
        latest = db.query(func.max(PriceData.date)).scalar()
        db.close()

        timezone = ZoneInfo(AUTO_REFRESH_TIMEZONE)
        now = datetime.now(timezone)
        last_market_day = _get_last_market_day(now)

        if not latest or latest < last_market_day:
            logger.info(
                "Catch-up refresh triggered: latest stored date is %s, last completed market day was %s",
                latest,
                last_market_day,
            )
            _run_refresh()
        else:
            logger.info("Market data is up to date (latest stored: %s).", latest)
    except Exception as e:
        logger.warning("Startup refresh check warning: %s", e)


def _scheduler_loop() -> None:
    logger.info(
        "Auto refresh enabled: weekdays at %02d:%02d %s",
        AUTO_REFRESH_HOUR,
        AUTO_REFRESH_MINUTE,
        AUTO_REFRESH_TIMEZONE,
    )
    # Check if a catch-up run is needed immediately upon startup
    _check_and_run_initial_refresh()

    while not _stop_event.wait(_seconds_until_next_run()):
        if _refresh_state["status"] != "running":
            logger.info("Starting scheduled Indian market refresh")
            _run_refresh()


def start_scheduler() -> None:
    global _scheduler_thread
    if not AUTO_REFRESH_ENABLED or (_scheduler_thread and _scheduler_thread.is_alive()):
        return
    _stop_event.clear()
    _scheduler_thread = Thread(target=_scheduler_loop, name="market-refresh-scheduler", daemon=True)
    _scheduler_thread.start()


def stop_scheduler() -> None:
    _stop_event.set()
