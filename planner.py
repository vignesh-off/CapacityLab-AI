"""Use the model only for intent. The selected scope, parameters and arithmetic are explicit."""

import hashlib
import json
import os
import re
import sqlite3
from contextlib import closing
from functools import lru_cache
from pathlib import Path
from typing import TypedDict

from langchain_core.runnables import RunnableLambda
from langgraph.graph import END, START, StateGraph

from forecast import FACTORS, project
from harness import session
from ranking import embed
from telemetry import DEMO, FLEET

INTENTS = {
    "usage": "What is our current storage usage and free space today?",
    "forecast": "How many days until we reach our storage quota or run out of space?",
    "scenario": "What if daily storage growth doubles or changes in this scenario?",
    "fleet": "Which tenants may run out of storage within 14 days?",
}


@lru_cache(maxsize=1)
def prototypes():
    return embed(list(INTENTS.values()))


def interpret(q):
    if not q.strip() or len(q) > 250:
        raise ValueError("Enter a short question.")
    sims = (prototypes() @ embed([q])[0]).tolist()
    labels = sorted(zip(INTENTS, sims), key=lambda t: -t[1])
    key, score = labels[0]
    if score < 0.36 or score - labels[1][1] < 0.025:
        raise ValueError("Unclear request. Use the controls or rephrase.")
    return {"intent": key, "score": round(score, 3)}


router = RunnableLambda(interpret)


def validate(intent, tenant, factor, question):
    if tenant not in (*DEMO, *FLEET, "fleet"):
        raise ValueError("Select a listed tenant.")
    if intent not in INTENTS or (intent == "fleet") != (tenant == "fleet"):
        raise ValueError(
            "Use Fleet watch for fleet questions and Planner for one tenant."
        )
    if factor not in FACTORS:
        raise ValueError("Unsupported growth multiplier.")
    q = question.lower()
    if any(k != tenant for k in re.findall(r"\borg-\d+\b", q)):
        raise ValueError("Question conflicts with selected tenant.")
    if any(
        t != tenant and re.search(r"\b" + re.escape(t) + r"\b", q)
        for t in (*DEMO, *FLEET)
    ):
        raise ValueError("Question conflicts with selected tenant.")
    # Only the visible scenario control can choose the multiplier.
    stated = [float(n) for n in re.findall(r"(\d+(?:\.\d+)?)\s*(?:x\b|×|times)", q)]
    for phrase, value in [
        (r"\b(double\w*|twice)\b", 2),
        (r"\btripl\w*\b", 3),
        (r"\bhalf\b", 0.5),
    ]:
        if re.search(phrase, q):
            stated.append(value)
    if re.search(r"\b(one|two|three) times", q):
        stated.extend(
            {"one": 1, "two": 2, "three": 3}[k]
            for k in re.findall(r"\b(one|two|three) times", q)
        )
    if "%" in q or re.search(
        r"\b(?:four|five|six|seven|eight|nine|ten) times|quadrupl|halv|-[0-9]",
        re.sub(r"org-\d+", "", q),
    ):
        raise ValueError("Use an explicit positive multiplier in the scenario control.")
    if stated and (intent != "scenario" or any(n != factor for n in stated)):
        raise ValueError(
            "Question and multiplier disagree. Select the matching factor."
        )
    if intent == "fleet" and any(n != "14" for n in re.findall(r"\d+", q)):
        raise ValueError("Fleet watch uses 14 days.")
    return {
        "tenant": tenant,
        "intent": intent,
        "factor": factor if intent == "scenario" else 1,
    }


class State(TypedDict, total=False):
    question: str
    intent: str
    tenant: str
    factor: float
    score: float
    rows: list
    base: dict
    scenario: dict
    verified: bool
    trace: list


async def run(tenant, factor=2, intent="scenario", question=""):
    def route(s):
        return (
            router.invoke(s["question"]) if s["question"] else {"intent": s["intent"]}
        )

    def check(s):
        return validate(s["intent"], s["tenant"], s["factor"], s["question"])

    async def read(s):
        async with session(
            {"CAPACITY_SCOPE": s["tenant"]},
            {"fleet_risk"} if tenant == "fleet" else {"usage", "forecast", "simulate"},
        ) as guard:
            if s["intent"] == "fleet":
                return {**await guard.call("fleet_risk"), "trace": guard.trace}
            usage = await guard.call("usage", tenant=tenant)
            if usage["tenant"] != tenant:
                raise ValueError("Tenant mismatch")
            values = {"rows": usage["rows"]}
            if s["intent"] != "usage":
                values["base"] = await guard.call("forecast", tenant=tenant)
            if s["intent"] == "scenario":
                values["scenario"] = await guard.call(
                    "simulate", tenant=tenant, factor=s["factor"]
                )
            return {**values, "trace": guard.trace}

    def verify(s):
        if s["intent"] == "fleet":
            if any(
                r["tenant"] not in FLEET or not 0 <= r["days"] <= 14 for r in s["rows"]
            ):
                raise ValueError("Invalid risk list")
        else:
            for name, f in [("base", 1), ("scenario", s["factor"])]:
                if name in s and s[name] != project(s["rows"], f):
                    raise ValueError("Verification mismatch")
        return {"verified": True}

    g = StateGraph(State)
    for node in [route, check, read, verify]:
        g.add_node(node.__name__, node)
    for a, b in [
        (START, "route"),
        ("route", "check"),
        ("check", "read"),
        ("read", "verify"),
        ("verify", END),
    ]:
        g.add_edge(a, b)
    return await g.compile().ainvoke(
        dict(tenant=tenant, factor=factor, intent=intent, question=question)
    )


HOME = Path(
    os.getenv("CAPACITY_HOME")
    or Path(os.getenv("LOCALAPPDATA") or Path.home()) / "CapacityLab-local"
)


def note_payload(result):
    if not result.get("verified") or "base" not in result:
        raise ValueError("Run a forecast first")
    return json.dumps(
        {k: result[k] for k in ("tenant", "base", "scenario") if k in result},
        sort_keys=True,
    )


def save_note(result, approved):
    if approved is not True:
        raise PermissionError("Confirm before saving")
    payload = note_payload(result)
    HOME.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(HOME / "notes.sqlite3")) as db, db:
        db.execute(
            "CREATE TABLE IF NOT EXISTS notes(id TEXT PRIMARY KEY,body TEXT,created DEFAULT CURRENT_TIMESTAMP)"
        )
        return db.execute(
            "INSERT OR IGNORE INTO notes(id,body) VALUES(?,?)",
            (hashlib.sha256(payload.encode()).hexdigest(), payload),
        ).rowcount


def notes():
    if not (HOME / "notes.sqlite3").exists():
        return []
    with closing(sqlite3.connect(HOME / "notes.sqlite3")) as db:
        return [
            dict(created=t, **json.loads(body))
            for t, body in db.execute(
                "SELECT created,body FROM notes ORDER BY rowid DESC"
            )
        ]
