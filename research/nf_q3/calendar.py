"""Shared cash market calendar, no heavy imports on availability checks."""

from datetime import date, datetime, timedelta, timezone
import os, json

IST = timezone(timedelta(hours=5, minutes=30))
CLOSED = {
    2026: "0115 0126 0303 0326 0331 0403 0414 0501 0528 0626 0914 1002 1020 1110 1124 1225",
    2027: "0126 0310 0322 0326 0414 0415 0419 0517 0616",
}
SPECIAL = {"2026-02-01", "2026-11-08", "2027-10-29"}


def trading(d):
    if d.year not in CLOSED:
        raise ValueError("Calendar needs review")
    overrides = json.loads(os.getenv("NF_SPECIAL_CLOSES","{}"))
    if str(d) in overrides:
        return overrides[str(d)] is not None
    return str(d) in SPECIAL or (
        d.weekday() < 5 and d.strftime("%m%d") not in CLOSED[d.year].split()
    )


def completed(now):
    now = now.astimezone(IST)
    d = now.date()
    if now.hour < (22 if str(d) in SPECIAL else 16):
        d -= timedelta(days=1)
    while not trading(d):
        d -= timedelta(days=1)
    return str(d)


def following(day):
    d = date.fromisoformat(day) + timedelta(days=1)
    while not trading(d):
        d += timedelta(days=1)
    return str(d)
