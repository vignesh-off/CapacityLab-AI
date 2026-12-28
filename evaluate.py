"""Fixed-origin validation (day 90) and test (day 120). Future rows supply labels only."""

import json
from pathlib import Path

from forecast import project
from telemetry import dataset


def measure(data, cutoff, window):
    methods = ("median", "linear")
    rows = []
    for tenant, series in data.items():
        prefix = series[:cutoff]
        if prefix[-1]["used_gb"] is None:
            continue
        if any(
            r["used_gb"] is not None and r["used_gb"] >= r["quota_gb"] for r in prefix
        ):
            continue
        forecasts = {m: project(prefix, method=m)["days"] for m in methods}
        future = series[cutoff : cutoff + window]
        if len(future) < window or any(r["used_gb"] is None for r in future):
            continue
        observed = next(
            (i for i, r in enumerate(future, 1) if r["used_gb"] >= r["quota_gb"]), None
        )
        rows.append({"tenant": tenant, "actual": observed, **forecasts})
    paired = [r for r in rows if all(r[m] is not None for m in (*methods, "actual"))]
    negatives = [r for r in rows if r["actual"] is None or r["actual"] > 14]
    metrics = {}
    for m in methods:
        errors = [abs(r[m] - r["actual"]) for r in paired]
        metrics[m] = dict(
            mae_days=round(sum(errors) / len(errors), 3) if errors else None,
            within14=sum(e <= 14 for e in errors),
            false_alerts=sum(r[m] is not None and r[m] <= 14 for r in negatives),
            misses=sum(
                (r[m] is None or r[m] > 14)
                and r["actual"] is not None
                and r["actual"] <= 14
                for r in rows
            ),
        )
    return dict(
        cutoff=cutoff,
        horizon=window,
        total=len(data),
        excluded=len(data) - len(rows),
        observed=sum(r["actual"] is not None for r in rows),
        censored=sum(r["actual"] is None for r in rows),
        paired=len(paired),
        negatives=len(negatives),
        positives=len(rows) - len(negatives),
        metrics=metrics,
        rows=rows,
    )


if __name__ == "__main__":
    report = {
        "validation": measure(dataset(), 90, 30),
        "test": measure(dataset(), 120, 60),
    }
    for s in report.values():
        print({k: v for k, v in s.items() if k != "rows"})
    Path("evaluation/report.json").write_text(
        json.dumps(report, indent=2), encoding="utf8"
    )
