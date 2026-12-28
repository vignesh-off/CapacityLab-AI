"""Deterministic fixture generator. All values are fictional and measured in GB."""

import csv
import random
from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path

DATA = Path(__file__).with_name("data") / "usage.csv"
DEMO = {
    "north": (100, [52, 55, 58, 61, 64, 67, 70]),
    "east": (120, [60, 62, 64, 104, 106, 108, 110]),
    "south": (100, [75] * 7),
}
FLEET = [f"org-{n:02d}" for n in range(1, 51)]


def generate():
    rng = random.Random(703)
    DATA.parent.mkdir(exist_ok=True)
    with DATA.open("w", encoding="utf8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            [
                "tenant_id",
                "date",
                "used_gb",
                "quota_gb",
                "table_gb",
                "index_gb",
                "pattern",
            ]
        )
        for i, key in enumerate(FLEET):
            pattern = [
                "steady",
                "plateau",
                "import",
                "retention",
                "index",
                "cold start",
                "ramp",
            ][i % 7]
            start = 116 if pattern == "cold start" else 0
            growth = rng.uniform(0.6, 3.3)
            initial = rng.uniform(26, 88)
            quota = round(initial + growth * (rng.uniform(122, 198) - start), 2)
            for day in range(180):
                dt = date(2026, 1, 1) + timedelta(days=day)
                if day < start:
                    w.writerow([key, dt, "", quota, "", "", pattern])
                    continue
                x = day - start
                if pattern == "plateau":
                    x = min(x, 97)
                used = initial + growth * x
                if pattern == "import" and day >= 116:
                    used += growth * (21 if i % 2 else 9)
                if pattern == "retention" and day >= 112:
                    used -= growth * 18
                if pattern == "index":
                    used += growth * 0.35 * max(0, day - 99)
                if pattern == "ramp":
                    used += growth * 0.8 * max(0, day - 133)
                if pattern != "plateau" or x < 97:
                    used += growth * rng.uniform(-0.32, 0.32)
                used = round(used, 2)
                index = round(
                    used * (0.18 + (0.002 * day if pattern == "index" else 0)), 2
                )
                w.writerow(
                    [key, dt, used, quota, round(used - index, 2), index, pattern]
                )


def history(tenant):
    if tenant in DEMO:
        limit, values = DEMO[tenant]
        return [
            dict(
                date=(date(2026, 4, 24) + timedelta(days=i)).isoformat(),
                used_gb=v,
                quota_gb=limit,
            )
            for i, v in enumerate(values)
        ]
    if tenant not in FLEET:
        raise ValueError("Unknown tenant")
    return dataset()[tenant]


@lru_cache(maxsize=1)
def dataset():
    data = {k: [] for k in FLEET}
    with DATA.open(encoding="utf8") as f:
        for r in csv.DictReader(f):
            data[r["tenant_id"]].append(
                dict(
                    date=r["date"],
                    used_gb=float(r["used_gb"]) if r["used_gb"] else None,
                    quota_gb=float(r["quota_gb"]),
                )
            )
    return data


if __name__ == "__main__":
    generate()
