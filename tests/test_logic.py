import pytest

from app.services import ask_service
from app.services.chart import choose_chart
from app.services.risk_service import classify


@pytest.mark.parametrize(
    "score,label", [(0.0, "LOW"), (0.29, "LOW"), (0.3, "MEDIUM"), (0.5, "HIGH"), (0.7, "CRITICAL"), (1.0, "CRITICAL")]
)
def test_severity_bands(score: float, label: str) -> None:
    assert classify(score) == label


def test_chart_line_for_time_series() -> None:
    spec = choose_chart(["month", "revenue"], [["2026-02-01", 5.0], ["2026-01-01", 4.0], ["2026-03-01", 6.0]])
    assert spec and spec["type"] == "line" and spec["x_values"][0] == "2026-01-01"


def test_chart_bar_for_category() -> None:
    spec = choose_chart(["carrier", "late_pct"], [["DTDC", 18.3], ["BlueDart", 12.1]])
    assert spec and spec["type"] == "bar"


def test_no_chart_for_single_row_or_text_only() -> None:
    assert choose_chart(["total"], [[5]]) is None
    assert choose_chart(["a", "b"], [["x", "y"], ["z", "w"]]) is None


def test_question_validation_and_key() -> None:
    with pytest.raises(ask_service.QuestionError):
        ask_service.validate("hi")
    with pytest.raises(ask_service.QuestionError):
        ask_service.validate("x" * 501)
    assert ask_service.question_key("Which carrier is worst?") == ask_service.question_key("  which carrier is  worst ")
