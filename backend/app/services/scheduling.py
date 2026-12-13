from dataclasses import dataclass
from datetime import date, timedelta

from app.models.enums import ScheduleStatus

SHIP_BUFFER_DAYS = 0


@dataclass(frozen=True)
class Schedule:
    status: ScheduleStatus
    ship_date: date | None
    delivery_date: date | None
    days_late: int | None


def suggest_schedule(
    *,
    base_date: date,
    lead_time_days: int,
    transit_days_max: int | None,
    need_date: date | None,
    today: date,
    closed: bool = False,
    buffer_days: int = SHIP_BUFFER_DAYS,
) -> Schedule:
    base_date = max(base_date, today)
    ready = base_date + timedelta(days=lead_time_days)
    if closed:
        return Schedule(
            status=ScheduleStatus.CLOSED,
            ship_date=None,
            delivery_date=None,
            days_late=None,
        )
    if transit_days_max is None:
        return Schedule(
            status=ScheduleStatus.NO_SHIPPING_METHOD,
            ship_date=ready,
            delivery_date=None,
            days_late=None,
        )
    assured = ready + timedelta(days=transit_days_max)
    if need_date is None:
        return Schedule(
            status=ScheduleStatus.NO_NEED_DATE,
            ship_date=ready,
            delivery_date=assured,
            days_late=None,
        )
    days_late = max(0, (assured - need_date).days)
    if need_date < today:
        return Schedule(
            status=ScheduleStatus.NEED_DATE_PASSED,
            ship_date=ready,
            delivery_date=assured,
            days_late=days_late,
        )
    latest_ship = need_date - timedelta(days=transit_days_max + buffer_days)
    if latest_ship < ready:
        return Schedule(
            status=ScheduleStatus.LATE,
            ship_date=ready,
            delivery_date=assured,
            days_late=days_late,
        )
    return Schedule(
        status=ScheduleStatus.ON_TIME,
        ship_date=latest_ship,
        delivery_date=need_date,
        days_late=0,
    )
