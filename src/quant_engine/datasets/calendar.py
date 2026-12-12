"""US equity daily session labels. Early closes count as one session."""

from datetime import timedelta

from .models import session_date

US_EXCHANGES = ("XNYS", "XNAS", "ARCX", "XASE")


def expected_sessions(exchange, start, end):
    if exchange not in US_EXCHANGES:
        raise ValueError(f"Unsupported calendar for {exchange}")
    if session_date(start) > session_date(end):
        raise ValueError("Start date must not exceed end date")
    try:
        import exchange_calendars as xc
    except ImportError:
        raise RuntimeError('Install the database extra: pip install -e ".[database]"') from None

    # Pad both ends so single dates and holiday-only ranges work too.
    try:
        calendar = xc.get_calendar("XNYS", start=start - timedelta(days=7),
                                   end=end + timedelta(days=7))
    except OverflowError:
        raise ValueError("Dates outside supported calendar range") from None
    return {day for day in calendar.sessions.date if start <= day <= end}
