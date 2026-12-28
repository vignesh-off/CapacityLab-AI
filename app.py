"""Local capacity planner with repeatable, fixed-date scenarios."""

import asyncio
import json
from datetime import date, timedelta
from pathlib import Path

import altair as alt
import streamlit as st

import planner
from forecast import FACTORS
from telemetry import DEMO, FLEET
from ui import shell

ART = """<path d="M24 21H230M24 60H230M24 99H230" stroke="#534995" stroke-width="1.5"/>
<path d="M28 96L77 70L115 77L157 41L213 17V102H28Z" fill="#7168d5" opacity=".4"/>
<path d="M28 96L77 70L115 77L157 41L213 17" stroke="#c7bfff" stroke-width="5" stroke-linejoin="round" fill="none"/>
<circle cx="157" cy="41" r="7" fill="#ffd394"/><circle cx="213" cy="17" r="9" fill="#ffd394"/>"""
views = {
    "Planner": (
        "When will storage fill up?",
        "Compare current growth with a change in daily demand.",
    ),
    "Fleet watch": (
        "Quotas needing attention",
        "Tenants already at capacity or projected to fill within 14 days.",
    ),
    "Planning notes": (
        "Saved forecasts",
        "Review the scenarios you chose to keep on this device.",
    ),
    "Backtest": (
        "Forecast performance",
        "Compare predictions with the next 60 days of synthetic demand.",
    ),
}
page = shell("Capacity Lab", "Storage planning", views, "#302967", "#ffd394", ART)
st.sidebar.caption("Synthetic snapshot · 30 Apr 2026")
st.sidebar.caption(
    "50 fictional tenants and 3 worked examples. No cloud account connected."
)


@st.cache_data(show_spinner=False, max_entries=100)
def query(key, factor, intent, question):
    return asyncio.run(planner.run(key, factor, intent, question))


def fetch(*args):
    try:
        with st.spinner("Checking the selected scope and reading usage…"):
            return query(*args)
    except ValueError as e:
        st.warning(str(e))
    except Exception as e:
        st.error(
            f"Read failed ({type(e).__name__}). Check setup or try the controls without a question."
        )
    st.stop()


def horizon(item):
    return str(item["days"]) + " days" if item["days"] is not None else item["status"]


def draw(result):
    rows = result["rows"]
    points = [
        {"Date": r["date"], "GB": r["used_gb"], "Series": "Observed"} for r in rows
    ]
    last = rows[-1]
    origin = date.fromisoformat(last["date"])
    end = 0
    for field, label in [("base", "Current growth"), ("scenario", "Scenario")]:
        line = result.get(field)
        if not line or line["daily"] is None or line["daily"] <= 0:
            continue
        if field == "scenario" and result["factor"] == 1:
            continue
        for i in range(min(line["days"], 30) + 1):
            end = max(end, i)
            points.append(
                {
                    "Date": str(origin + timedelta(days=i)),
                    "GB": round(line["used"] + i * line["daily"], 3),
                    "Series": label,
                }
            )
    for dt in [rows[0]["date"], str(origin + timedelta(days=end))]:
        points.append({"Date": dt, "GB": last["quota_gb"], "Series": "Quota"})
    labels = [
        s
        for s in ["Observed", "Current growth", "Scenario", "Quota"]
        if any(p["Series"] == s for p in points)
    ]
    colors = dict(
        zip(
            ["Observed", "Current growth", "Scenario", "Quota"],
            ["#362681", "#168880", "#dc6928", "#8786a0"],
        )
    )
    chart = (
        alt.Chart(alt.Data(values=points))
        .mark_line(strokeWidth=2.8, point=True)
        .encode(
            x=alt.X("Date:T", title=None, axis=alt.Axis(format="%d %b", tickCount=7)),
            y=alt.Y("GB:Q", scale=alt.Scale(zero=False), title="Storage (GB)"),
            color=alt.Color(
                "Series:N",
                scale=alt.Scale(domain=labels, range=[colors[s] for s in labels]),
                legend=alt.Legend(orient="top", title=None),
            ),
            strokeDash=alt.StrokeDash(
                "Series:N",
                scale=alt.Scale(
                    domain=labels,
                    range=[[6, 5] if s == "Quota" else [1, 0] for s in labels],
                ),
                legend=None,
            ),
            tooltip=["Date:T", "Series:N", "GB:Q"],
        )
        .properties(height=230)
    )
    st.altair_chart(chart, width="stretch")


if page == "Planner":
    a, b, c = st.columns([1, 1.4, 1])
    key = a.selectbox("Tenant", [*DEMO, *FLEET])
    task = b.selectbox("View", ["Scenario", "Forecast", "Usage"])
    factor = c.selectbox(
        "Growth multiplier",
        FACTORS,
        index=2,
        format_func=lambda v: f"{v:g}×",
        disabled=task != "Scenario",
    )
    with st.expander("Ask a question with MiniLM"):
        st.caption(
            "Choose Scenario and 2×, then try “What if daily storage growth doubles?” Clear the field to use only the controls. The question selects the view. The controls set tenant and multiplier."
        )
        question = st.text_input(
            "Optional question", max_chars=250, key=f"q-{key}-{task}-{factor}"
        ).strip()
    result = fetch(key, factor, task.lower(), question)
    if question:
        st.info(f"Detected {result['intent']} · similarity {result['score']:.3f}")
    last = result["rows"][-1]
    if last["used_gb"] is None:
        st.warning("No current observation.")
        st.stop()
    metrics = [
        ("Used", f"{last['used_gb']:g} GB"),
        ("Quota", f"{last['quota_gb']:g} GB"),
    ]
    if "base" in result:
        metrics.append(("At current growth", horizon(result["base"])))
    if "scenario" in result:
        metrics.append((f"At {factor:g}× growth", horizon(result["scenario"])))
    for col, (label, value) in zip(st.columns(len(metrics)), metrics):
        col.metric(label, value, border=True)
    with st.container(border=True):
        st.html('<div class="label">Storage demand · GB</div>')
        draw(result)
        st.caption(
            "Projections stop at the first full day or 30 days, whichever comes first. The quota stays fixed."
        )
    if "base" in result:
        base = result["base"]
        if base["daily"] and base["daily"] > 0:
            st.write(
                f"**{base['free']:g} GB free** at {base['daily']:g} GB/day · estimated full date {base['due'] or 'outside display range'}"
            )
            if "scenario" in result:
                case = result["scenario"]
                st.write(
                    f"At {case['daily']:g} GB/day the estimated full date is {case['due'] or 'outside display range'}."
                )
        else:
            st.info(base["status"])
        identity = planner.note_payload(result)
        confirm = st.checkbox("Confirm local save", key="accept" + identity)
        if st.button("Save note", disabled=not confirm, type="primary"):
            st.success(
                "Note saved."
                if planner.save_note(result, confirm)
                else "Already saved."
            )
    with st.expander("Read-only MCP trace"):
        st.dataframe(result["trace"], hide_index=True)
elif page == "Fleet watch":
    rows = fetch("fleet", 1, "fleet", "")["rows"]
    st.metric("Within 14 days", len(rows))
    st.dataframe(rows, hide_index=True)
    st.caption(
        "Free space in GB. Daily growth in GB/day. A zero-day estimate means the quota has already been reached."
    )
elif page == "Planning notes":
    notes = planner.notes()
    if notes:
        st.dataframe(
            [
                {
                    "UTC": r["created"],
                    "Tenant": r["tenant"],
                    "Current": horizon(r["base"]),
                    "Multiplier": r.get("scenario", {}).get("factor"),
                    "Scenario": horizon(r["scenario"]) if "scenario" in r else "—",
                }
                for r in notes
            ],
            hide_index=True,
        )
    else:
        st.info("Save a forecast in Planner to see it here.")
else:
    report = json.loads(
        Path(__file__).with_name("evaluation").joinpath("report.json").read_text()
    )["test"]
    st.subheader("Compare methods")
    st.write(
        f"{report['observed']} quota crossings observed. Both methods gave a date for {report['paired']} of them."
    )
    st.dataframe(
        [
            {
                "Method": m,
                "Mean absolute error (days)": r["mae_days"],
                "Within 14 days": r["within14"],
                "False alerts": r["false_alerts"],
                "Missed alerts": r["misses"],
            }
            for m, r in report["metrics"].items()
        ],
        hide_index=True,
    )
    st.caption(
        "Alert window of 14 days. Errors use paired forecasts only. A blank actual value means no crossing was observed during follow-up."
    )
    st.dataframe(report["rows"], hide_index=True)
