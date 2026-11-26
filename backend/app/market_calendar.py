"""
market_calendar.py — NSE Market Holiday Calendar & Trading Day Helpers
=======================================================================
Provides NSE (National Stock Exchange of India) holiday awareness so the
scheduler and data freshness checks skip weekends and official NSE holidays.
"""

from datetime import date, datetime, timedelta

# Official NSE equity market holidays (2025-2026)
NSE_HOLIDAYS: set[date] = {
    # 2025
    date(2025, 2, 26),   # Mahashivratri
    date(2025, 3, 14),   # Holi
    date(2025, 3, 31),   # Id-Ul-Fitr (Ramzan Eid)
    date(2025, 4, 10),   # Shri Mahavir Jayanti
    date(2025, 4, 14),   # Dr. Baba Saheb Ambedkar Jayanti
    date(2025, 4, 18),   # Good Friday
    date(2025, 5, 1),    # Maharashtra Day
    date(2025, 8, 15),   # Independence Day
    date(2025, 8, 27),   # Ganesh Chaturthi
    date(2025, 10, 2),   # Mahatma Gandhi Jayanti / Dussehra
    date(2025, 10, 21),  # Diwali Laxmi Pujan
    date(2025, 10, 22),  # Diwali Balipratipada
    date(2025, 11, 5),   # Prakash Gurpurb Sri Guru Nanak Dev
    date(2025, 12, 25),  # Christmas
    # 2026
    date(2026, 1, 26),   # Republic Day
    date(2026, 3, 3),    # Holi
    date(2026, 3, 20),   # Id-Ul-Fitr (Ramzan Eid)
    date(2026, 3, 26),   # Shri Ram Navami
    date(2026, 3, 31),   # Shri Mahavir Jayanti
    date(2026, 4, 3),    # Good Friday
    date(2026, 4, 14),   # Dr. Baba Saheb Ambedkar Jayanti
    date(2026, 5, 1),    # Maharashtra Day
    date(2026, 5, 27),   # Bakri Id
    date(2026, 6, 26),   # Muharram
    date(2026, 9, 14),   # Ganesh Chaturthi
    date(2026, 10, 2),   # Mahatma Gandhi Jayanti
    date(2026, 10, 20),  # Dussehra
    date(2026, 11, 10),  # Diwali Balipratipada
    date(2026, 11, 24),  # Prakash Gurpurb Sri Guru Nanak Dev
    date(2026, 12, 25),  # Christmas
}


def is_nse_trading_day(d: date) -> bool:
    """Return True if `d` is a weekday and not an NSE holiday."""
    return d.weekday() < 5 and d not in NSE_HOLIDAYS


def get_next_nse_trading_day(d: date) -> date:
    """Return `d` if it is a trading day, otherwise the next NSE trading day."""
    candidate = d
    while not is_nse_trading_day(candidate):
        candidate += timedelta(days=1)
    return candidate


def get_last_nse_trading_day(now: datetime, market_close_hour: int = 16) -> date:
    """
    Calculate the most recent date on which the NSE market has completed a session.
    """
    candidate = now.date()
    if is_nse_trading_day(candidate) and now.hour < market_close_hour:
        candidate -= timedelta(days=1)

    while not is_nse_trading_day(candidate):
        candidate -= timedelta(days=1)

    return candidate
