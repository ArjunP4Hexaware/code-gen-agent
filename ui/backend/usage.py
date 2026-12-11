"""post252: the Usage page - how the App is used, from one record per run.

Every run the App starts (Generate, or a re-run with answers) writes
``app_usage/<run_id>.json`` in the OUTPUTS role when it ends (beside
``app_feedback/``; a remote role keeps it across restarts). A cancelled run writes
none (the App's "nothing recorded" rule for Cancel run). Runs from before this
version have no record and are not counted: the page says when counting began.

A record holds counts and kinds only - who started the run (the Apps proxy's
``x-forwarded-email``, ``feedback.who``), when, its end state and generate outcome,
how many STTMs, the open questions, the model calls / tokens and their cost
(``run_history.entry_cost`` at the record's prices), the error's TYPE (never its
message) and the version. No document name, cell or error text: nothing a
client document says.

Who sees what (the unified agent's rule, its C26; Soham, 2026-12-11): the usage
admins - the ``ACFC_USAGE_ADMINS`` environment variable (comma-separated) plus
the feedback admins (``feedback_admins.txt`` in the state root), compared
case-insensitively - see everyone's runs (``"scope": "all"``); anyone else only
the runs they started (``"own"``, no feedback count). Filtered here, on the
server; a request can't widen it.

``report`` has the STTM agent's Usage report shape (range / totals / statuses /
kinds / weeks / users / feedback / generated_at) so the unified agent's Usage
pages read alike, plus ``scope`` and ``counting_since``. Weeks start on Monday
(UTC) and run from the first run's week to the last one's with no week left out.
"""

from __future__ import annotations

import json
import logging
import os
import re
import secrets
import statistics
from datetime import date, datetime, timedelta, timezone

from fastapi import APIRouter, HTTPException, Query, Request

from codegen.reasoning.usage import TOKEN_FIELDS
from codegen.storage import StorageError, StorageNotFound
from ui.backend import feedback
from ui.backend.run_history import COMPLETED_OUTCOMES, entry_cost, is_live

log = logging.getLogger(__name__)

ROOT = "app_usage"
ADMINS_ENV = "ACFC_USAGE_ADMINS"
RUN_ID_RE = re.compile(r"^run_\d{8}_\d{6}_[0-9a-f]{6}$")
KINDS = ("new", "rerun")
OPEN_FEEDBACK = ("new", "in_progress")


# ---------------------------------------------------------------- the record

def new_run_id(now: datetime) -> str:
    return f"run_{now.astimezone(timezone.utc).strftime('%Y%m%d_%H%M%S')}_{secrets.token_hex(3)}"


def _iso(t: datetime) -> str:
    return t.astimezone(timezone.utc).isoformat(timespec="seconds")


def _usage_dicts(model_usage) -> list[dict]:
    return [u.as_dict() if hasattr(u, "as_dict") else dict(u) for u in model_usage or []]


def build_record(*, run_id: str, user: str | None, started_at: datetime, ended_at: datetime,
                 wall_seconds: float, waited_seconds: float, state: str, outcome: str | None,
                 kind: str, sttm_count: int, output_parts, run_label: str | None,
                 model_usage, questions_open: int, feeds_held: int,
                 error_type: str | None, version: str, prices=None) -> dict:
    """One run's record. The cost counts live calls only (a mock run has none: no
    cost, left out of the cost figures); None when a live call's tokens were not
    measured or its model has no price."""
    live = [u for u in _usage_dicts(model_usage) if is_live(u)]
    calls = sum(int(u.get("calls") or 0) for u in live)
    tokens = {n: sum(int(u.get(n) or 0) for u in live) for n in TOKEN_FIELDS}
    cost = None
    if calls:
        priced = entry_cost({
            "calls": calls,
            "tokens_measured": tokens["input_tokens"] + tokens["output_tokens"] > 0,
            "stages": [{"stage": u.get("stage"), "provider": u.get("provider"),
                        "model": u.get("model"), "calls": int(u.get("calls") or 0),
                        **{n: int(u.get(n) or 0) for n in TOKEN_FIELDS}}
                       for u in live if int(u.get("calls") or 0)],
        }, prices)
        cost = priced["cost_usd"] if priced else None
    return {
        "run_id": run_id,
        "run_label": run_label,
        "user": (user or feedback.LOCAL_USER).strip().lower(),
        "started_at": _iso(started_at),
        "ended_at": _iso(ended_at),
        "wall_seconds": round(max(wall_seconds, 0.0), 1),
        "waited_seconds": round(max(waited_seconds, 0.0), 1),
        "state": state,
        "outcome": outcome,
        "kind": kind if kind in KINDS else "new",
        "sttm_count": int(sttm_count),
        "output_parts": list(output_parts or []),
        "questions_open": int(questions_open),
        "feeds_held": int(feeds_held),
        "provider": "live" if live else "mock",
        "calls": calls,
        **tokens,
        "cost_usd": cost,
        "error_type": error_type,
        "version": version,
    }


def save(outputs, rec: dict) -> None:
    if not RUN_ID_RE.match(rec.get("run_id") or ""):
        raise ValueError(f"bad run id {rec.get('run_id')!r}")
    outputs.write_bytes(f"{ROOT}/{rec['run_id']}.json",
                        (json.dumps(rec, indent=2) + "\n").encode("utf-8"))


def load(outputs) -> list[dict]:
    """Every readable record, oldest first; an unreadable one is skipped (logged)."""
    try:
        entries = outputs.list(ROOT)
    except (StorageNotFound, FileNotFoundError):
        return []
    out = []
    for name in sorted(e.name for e in entries if not e.is_dir):
        if not name.endswith(".json") or not RUN_ID_RE.match(name[:-5]):
            continue
        try:
            out.append(json.loads(outputs.read_bytes(f"{ROOT}/{name}").decode("utf-8")))
        except (StorageError, OSError, ValueError) as exc:
            log.warning("usage: skipped %s (%s)", name, type(exc).__name__)
    return out


# ---------------------------------------------------------------- who sees what

def admins(stores) -> set[str]:
    """The usage admins (lower case): ``ACFC_USAGE_ADMINS`` + the feedback admins."""
    env = {a.strip().lower() for a in (os.environ.get(ADMINS_ENV) or "").split(",") if a.strip()}
    return env | feedback.admins(stores)


# ---------------------------------------------------------------- the report

def _parse_day(value: str | None, name: str) -> date | None:
    if not value:
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        raise ValueError(f"{name} must be a date like 2026-12-01") from None


def _when(iso: str | None) -> datetime | None:
    try:
        t = datetime.fromisoformat(str(iso).replace("Z", "+00:00"))
    except ValueError:
        return None
    return t if t.tzinfo else t.replace(tzinfo=timezone.utc)


def _monday(t: datetime) -> date:
    d = t.astimezone(timezone.utc).date()
    return d - timedelta(days=d.weekday())


def _median(values: list[float], digits: int) -> float | None:
    return round(statistics.median(values), digits) if values else None


def _feedback_counts(outputs) -> dict:
    try:
        subs = feedback.list_for(outputs, None, limit=100_000)
    except Exception as exc:  # noqa: BLE001 - the page still shows the runs
        log.warning("usage: feedback not read (%s)", type(exc).__name__)
        return {"total": 0, "open": 0}
    return {"total": len(subs), "open": sum(1 for s in subs if s.get("status") in OPEN_FEEDBACK)}


def report(records: list[dict], start: str | None = None, end: str | None = None, *,
           user: str | None = None, feedback_counts: dict | None = None) -> dict:
    """The page's figures for runs started from *start* to *end* (ISO dates, both
    included; either may be left out). ``user`` = only that person's runs (scope
    own); None = everyone's (scope all). ValueError for a date that isn't one."""
    first, last = _parse_day(start, "from"), _parse_day(end, "to")
    timed = [(r, _when(r.get("started_at"))) for r in records]
    timed = [(r, t) for r, t in timed if t is not None]
    since = min((t for _, t in timed), default=None)
    rows = []
    for r, t in timed:
        day = t.astimezone(timezone.utc).date()
        if (first and day < first) or (last and day > last):
            continue
        who = (r.get("user") or "unknown").strip().lower()
        if user is not None and who != user.strip().lower():
            continue
        rows.append({"r": r, "at": t, "user": who,
                     "completed": r.get("outcome") in COMPLETED_OUTCOMES,
                     "needs_answers": r.get("state") == "needs_answers"
                     or r.get("outcome") == "NEEDS_ANSWERS",
                     "failed": r.get("state") == "failed",
                     "cost": r.get("cost_usd") if r.get("provider") == "live" else None,
                     "minutes": (float(r["wall_seconds"]) / 60
                                 if isinstance(r.get("wall_seconds"), (int, float)) else None)})

    def count(fn) -> dict:
        out: dict[str, int] = {}
        for row in rows:
            key = fn(row)
            out[key] = out.get(key, 0) + 1
        return dict(sorted(out.items(), key=lambda kv: (-kv[1], kv[0])))

    def cost_sum(group) -> float:
        return round(sum(g["cost"] for g in group if g["cost"] is not None), 4)

    costs = [row["cost"] for row in rows if row["cost"] is not None]
    minutes = [row["minutes"] for row in rows if row["minutes"] is not None]
    totals = {
        "runs": len(rows), "users": len({row["user"] for row in rows}),
        "completed": sum(row["completed"] for row in rows),
        "needs_answers": sum(row["needs_answers"] for row in rows),
        "failed": sum(row["failed"] for row in rows),
        "live_runs": sum(row["r"].get("provider") == "live" for row in rows),
        "cost_usd": round(sum(costs), 4), "runs_with_cost": len(costs),
        "median_cost_usd": _median(costs, 4), "median_minutes": _median(minutes, 1),
    }

    weeks = []
    if rows:
        by_week: dict[date, list[dict]] = {}
        for row in rows:
            by_week.setdefault(_monday(row["at"]), []).append(row)
        w, stop = min(by_week), max(by_week)
        while w <= stop:
            group = by_week.get(w, [])
            weeks.append({"week": w.isoformat(), "runs": len(group),
                          "users": len({g["user"] for g in group}),
                          "completed": sum(g["completed"] for g in group),
                          "failed": sum(g["failed"] for g in group),
                          "cost_usd": cost_sum(group)})
            w += timedelta(days=7)

    by_user: dict[str, list[dict]] = {}
    for row in rows:
        by_user.setdefault(row["user"], []).append(row)
    users = [{"user": u, "runs": len(g), "completed": sum(x["completed"] for x in g),
              "needs_answers": sum(x["needs_answers"] for x in g),
              "failed": sum(x["failed"] for x in g), "cost_usd": cost_sum(g),
              "last_active": _iso(max(x["at"] for x in g))}
             for u, g in by_user.items()]
    users.sort(key=lambda x: (-x["runs"], x["user"]))

    return {
        "scope": "all" if user is None else "own",
        "range": {"from": first.isoformat() if first else None,
                  "to": last.isoformat() if last else None},
        "counting_since": since.astimezone(timezone.utc).date().isoformat() if since else None,
        "totals": totals,
        "statuses": count(lambda row: row["r"].get("outcome") or row["r"].get("state")
                          or "unknown"),
        "kinds": count(lambda row: row["r"].get("kind") or "new"),
        "weeks": weeks,
        "users": users,
        "feedback": feedback_counts,
        "generated_at": _iso(datetime.now(timezone.utc)),
    }


# ---------------------------------------------------------------- the route

router = APIRouter()


def _stores():
    from ui.backend import main, stores

    return stores.get_stores(main._require_store().config)


@router.get("/api/usage")
def get_usage(request: Request, start: str | None = Query(None, alias="from"),
              end: str | None = Query(None, alias="to")) -> dict:
    """How the App is used: runs, people, outcomes, time and cost by week and by
    person - everyone's for a usage admin, the caller's own for anyone else."""
    stores = _stores()
    user = feedback.who(request)
    is_admin = user.strip().lower() in admins(stores)
    try:
        body = report(load(stores.outputs), start, end, user=None if is_admin else user,
                      feedback_counts=_feedback_counts(stores.outputs) if is_admin else None)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    return {**body, "user": user, "usage_admin": is_admin}
