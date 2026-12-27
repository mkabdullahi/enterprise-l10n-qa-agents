import pytest

from shared.schemas import JudgeFeedback


def test_judge_feedback_schema():
    fb = JudgeFeedback(status="fail", severity="high", feedback="Missing {user_name} in ar-SA.")
    assert fb.severity == "high"


def test_judge_feedback_rejects_bad_status():
    with pytest.raises(ValueError):
        JudgeFeedback(status="unknown", severity="low", feedback="bad")
