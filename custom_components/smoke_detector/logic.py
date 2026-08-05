"""Deadline and status calculation. Pure functions, testable without hass.

Ported from the standalone add-on (app/logic.py) unchanged apart from
sourcing its thresholds from const.py instead of a settings module.
"""
from dataclasses import dataclass
from datetime import date

from .const import REMINDER_DAYS, REPLACEMENT_REMINDER_DAYS

# Traffic light: ok < due < overdue (sortable by urgency)
RANK = {"ok": 0, "due": 1, "overdue": 2}


def _parse(d) -> date | None:
    if not d:
        return None
    if isinstance(d, date):
        return d
    return date.fromisoformat(str(d)[:10])


def add_years(d: date, years: int) -> date:
    """Date + N years, Feb 29 -> Feb 28 handled."""
    try:
        return d.replace(year=d.year + years)
    except ValueError:
        return d.replace(month=2, day=28, year=d.year + years)


@dataclass
class Status:
    next_inspection: date
    days_until_inspection: int
    inspection_status: str     # ok | due | overdue
    replacement_due: date
    days_until_replacement: int
    replacement_status: str    # ok | due | overdue
    overall: str                # the worse of the two
    last_inspection: date | None


def calculate_status(detector: dict, last: dict | None, today: date | None = None) -> Status:
    """detector: dict with commissioned_date, lifespan_years.
    last: dict of the last inspection, or None."""
    today = today or date.today()
    commissioned = _parse(detector["commissioned_date"])
    lifespan = int(detector.get("lifespan_years") or 10)

    last_date = _parse(last["date"]) if last else None
    base = last_date or commissioned            # never inspected -> from commissioning date
    next_date = add_years(base, 1)
    days_inspection = (next_date - today).days

    if days_inspection < 0:
        inspection_status = "overdue"
    elif days_inspection <= REMINDER_DAYS:
        inspection_status = "due"
    else:
        inspection_status = "ok"

    replacement = add_years(commissioned, lifespan)
    days_replacement = (replacement - today).days
    if days_replacement < 0:
        replacement_status = "overdue"
    elif days_replacement <= REPLACEMENT_REMINDER_DAYS:
        replacement_status = "due"
    else:
        replacement_status = "ok"

    overall = inspection_status if RANK[inspection_status] >= RANK[replacement_status] else replacement_status

    return Status(
        next_inspection=next_date,
        days_until_inspection=days_inspection,
        inspection_status=inspection_status,
        replacement_due=replacement,
        days_until_replacement=days_replacement,
        replacement_status=replacement_status,
        overall=overall,
        last_inspection=last_date,
    )
