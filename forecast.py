"""Forecast horizon is the first whole day at or above a fixed quota."""

import math
from datetime import date, timedelta
from statistics import median

FACTORS = (1, 1.5, 2, 3)


def project(rows, factor=1, method="median"):
    if factor not in FACTORS or method not in ("median", "linear"):
        raise ValueError("Unsupported scenario")
    if not rows:
        raise ValueError("No measurements")
    history = rows[-14:]
    last = history[-1]
    quota = last["quota_gb"]
    used = last["used_gb"]
    if not math.isfinite(quota) or quota <= 0:
        raise ValueError("Invalid quota")
    dates = [date.fromisoformat(r["date"]) for r in history]
    if dates != sorted(set(dates)):
        raise ValueError("Invalid chronology")
    points = [
        ((d - dates[0]).days, r["used_gb"])
        for d, r in zip(dates, history)
        if r["used_gb"] is not None
    ]
    if any(not math.isfinite(y) or y < 0 for _, y in points):
        raise ValueError("Invalid usage")
    free = None if used is None else max(0, quota - used)
    slope = None
    days = None
    due = None
    if free == 0:
        days = 0
        status = "Full"
    elif used is None or len(points) < 3:
        status = "Insufficient data"
    else:
        diffs = [(b - a) / (j - i) for (i, a), (j, b) in zip(points, points[1:])]
        mid = sum(x for x, y in points) / len(points)
        slope = (
            median(diffs)
            if method == "median"
            else sum((x - mid) * y for x, y in points)
            / sum((x - mid) ** 2 for x, y in points)
        )
        slope = round(slope * factor, 8)
        if slope <= 0:
            status = "No growth"
        else:
            days = math.ceil(round(free / slope, 8))
            status = "Watch" if days <= 14 else "Later"
    if days is not None and days < 100000:
        due = (dates[-1] + timedelta(days=days)).isoformat()
    return dict(
        as_of=last["date"],
        used=used,
        quota=quota,
        free=round(free, 5) if free is not None else None,
        daily=slope,
        days=days,
        due=due,
        status=status,
        factor=factor,
        points=len(points),
    )


def risk(data, cutoff=120, horizon=14):
    result = []
    for key, rows in data.items():
        r = project(rows[:cutoff])
        if r["days"] is not None and r["days"] <= horizon:
            result.append(
                dict(
                    tenant=key,
                    free=r["free"],
                    daily=r["daily"],
                    days=r["days"],
                    due=r["due"],
                )
            )
    return sorted(result, key=lambda r: (r["days"], r["tenant"]))
