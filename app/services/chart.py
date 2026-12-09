"""Pick a chart from the result shape (no LLM): time column -> line, category + number -> bar."""

import re
from typing import Any

DATE_RE = re.compile(r"^\d{4}-\d{2}(-\d{2})?")
TIME_NAMES = ("month", "date", "week", "day", "quarter", "year", "period")


def _is_num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def choose_chart(columns: list[str], rows: list[list[Any]]) -> dict | None:
    if len(rows) < 2 or len(columns) < 2:
        return None
    numeric = [
        i
        for i in range(len(columns))
        if all(_is_num(r[i]) or r[i] is None for r in rows) and any(_is_num(r[i]) for r in rows)
    ]
    non_numeric = [i for i in range(len(columns)) if i not in numeric]

    time_idx = next(
        (
            i
            for i in range(len(columns))
            if any(t in columns[i].lower() for t in TIME_NAMES)
            and all(r[i] is None or DATE_RE.match(str(r[i])) or _is_num(r[i]) for r in rows)
        ),
        None,
    )
    if time_idx is not None:
        ys = [i for i in numeric if i != time_idx][:3]
        if ys:
            ordered = sorted(rows, key=lambda r: str(r[time_idx]))
            return {
                "type": "line",
                "x": columns[time_idx],
                "x_values": [str(r[time_idx])[:10] for r in ordered],
                "series": [{"name": columns[i], "values": [r[i] for r in ordered]} for i in ys],
            }

    if non_numeric and numeric and len(rows) <= 40:
        label_idx = non_numeric[0]
        ys = numeric[:2]
        return {
            "type": "bar",
            "x": columns[label_idx],
            "x_values": [str(r[label_idx]) for r in rows],
            "series": [{"name": columns[i], "values": [r[i] for r in rows]} for i in ys],
        }
    return None
