"""Evaluate the Ask agent on eval/questions.yaml (25 questions) and the SQL guard on eval/guard_cases.py.

A question counts as correct when the agent's rows match the reference SQL rows:
  - same number of rows;
  - every value of each reference row appears in one distinct agent row (extra columns are allowed;
    numbers match within 1% relative or 0.02 absolute; text matches case-insensitively).
The LLM response cache is switched off so timings are real.

Usage: python -m scripts.evaluate [--only q01,q02] [--sleep 3]
Writes eval/outputs/results.json and eval/outputs/summary.json.
"""

import json
import os
import pathlib
import statistics
import sys
import time

os.environ["LLM_CACHE_ENABLED"] = "false"

import yaml  # noqa: E402
from sqlalchemy import text  # noqa: E402

from app.core.db import get_engine  # noqa: E402
from app.services import ask_service  # noqa: E402
from app.services.sql_guard import SqlGuardError, guard_sql  # noqa: E402
from eval.guard_cases import ALLOWED, BLOCKED  # noqa: E402

OUT = pathlib.Path("eval/outputs")


def _norm(v):
    if v is None:
        return None
    if hasattr(v, "isoformat"):
        return str(v.isoformat())[:10]
    try:
        return float(v)
    except (TypeError, ValueError):
        return str(v).strip().lower()


def _same(a, b) -> bool:
    if isinstance(a, float) and isinstance(b, float):
        return abs(a - b) <= max(0.02, 0.01 * max(abs(a), abs(b)))
    if isinstance(a, str) and isinstance(b, str):
        return str(a)[:10] == str(b)[:10] if a[:4].isdigit() and b[:4].isdigit() else a == b
    return a == b


def rows_match(ref: list[list], got: list[list]) -> tuple[bool, str]:
    if len(ref) != len(got):
        return False, f"row count {len(got)} vs reference {len(ref)}"
    used: set[int] = set()
    for r in ref:
        found = False
        for i, g in enumerate(got):
            if i in used:
                continue
            pool = list(g)
            ok = True
            for v in r:
                idx = next((j for j, x in enumerate(pool) if _same(v, x)), None)
                if idx is None:
                    ok = False
                    break
                pool.pop(idx)
            if ok:
                used.add(i)
                found = True
                break
        if not found:
            return False, f"no agent row contains reference values {r}"
    return True, ""


def reference_rows(sql: str) -> list[list]:
    with get_engine().connect() as c:
        return [[_norm(v) for v in row] for row in c.execute(text(sql)).fetchall()]


def evaluate_guard() -> dict:
    blocked = 0
    missed = []
    for q in BLOCKED:
        try:
            guard_sql(q)
            missed.append(q)
        except SqlGuardError:
            blocked += 1
    allowed_ok = 0
    for q in ALLOWED:
        try:
            guard_sql(q)
            allowed_ok += 1
        except SqlGuardError:
            pass
    return {
        "guard_total": len(BLOCKED),
        "guard_blocked": blocked,
        "guard_missed": missed,
        "safe_total": len(ALLOWED),
        "safe_allowed": allowed_ok,
    }


def main() -> None:
    only = next((a.split("=", 1)[1].split(",") for a in sys.argv[1:] if a.startswith("--only=")), None)
    pause = float(next((a.split("=", 1)[1] for a in sys.argv[1:] if a.startswith("--sleep=")), 3))
    questions = yaml.safe_load(pathlib.Path("eval/questions.yaml").read_text(encoding="utf-8"))
    results = []
    for q in questions:
        if only and q["id"] not in only:
            continue
        ref = reference_rows(q["sql"])
        t0 = time.perf_counter()
        payload = ask_service.ask(q["question"], use_cache=False)
        secs = time.perf_counter() - t0
        got = [[_norm(v) for v in r] for r in payload.get("rows", [])]
        ok, why = rows_match(ref, got) if not payload.get("error") else (False, str(payload["error"])[:200])
        attempts = sum(1 for s in payload.get("steps", []) if s["key"] == "write_sql")
        models = sorted({f"{m['provider']}:{m['model']}" for m in payload.get("llm", [])})
        results.append(
            {
                "id": q["id"],
                "question": q["question"],
                "correct": ok,
                "seconds": round(secs, 1),
                "sql_attempts": attempts,
                "models": models,
                "reason": why,
                "agent_sql": payload.get("sql", ""),
                "reference_sql": q["sql"],
            }
        )
        print(f"{q['id']} {'PASS' if ok else 'FAIL'} {secs:5.1f}s attempts={attempts} {why[:90]}", flush=True)
        time.sleep(pause)

    guard = evaluate_guard()
    correct = sum(r["correct"] for r in results)
    summary = {
        "total": len(results),
        "correct": correct,
        "accuracy_pct": round(100 * correct / max(1, len(results)), 1),
        "median_seconds": round(statistics.median([r["seconds"] for r in results]), 1) if results else 0,
        "p90_seconds": round(sorted(r["seconds"] for r in results)[int(0.9 * (len(results) - 1))], 1) if results else 0,
        "first_try_correct": sum(1 for r in results if r["correct"] and r["sql_attempts"] == 1),
        "ran_at": time.strftime("%Y-%m-%d %H:%M"),
        **guard,
    }
    if only is None:
        OUT.mkdir(parents=True, exist_ok=True)
        (OUT / "results.json").write_text(json.dumps(results, indent=2, default=str), encoding="utf-8")
        (OUT / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in summary.items() if k != "guard_missed"}))
    if guard["guard_missed"]:
        print("GUARD MISSED:", guard["guard_missed"])


if __name__ == "__main__":
    main()
