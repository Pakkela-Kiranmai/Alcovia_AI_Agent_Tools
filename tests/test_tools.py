
import copy

import pytest

from src.data_loader import load_all_data
from src.tools import (
    ToolError,
    list_students,
    get_roadmap,
    list_sessions,
    get_progress,
    search_faqs,
    reschedule_session,
    escalate_to_coach,
    log_feedback,
)


@pytest.fixture
def data():
    """Load a fresh copy of the original dataset for every test."""
    return copy.deepcopy(load_all_data())


def test_list_students_returns_only_accessible_students(data):
    result = list_students(data, "P001", "parent", {})

    assert len(result["students"]) == 1
    assert result["students"][0]["student_id"] == "ST001"
    assert "phone" not in result["students"][0]
    assert "email" not in result["students"][0]


def test_get_roadmap_returns_student_roadmap(data):
    result = get_roadmap(
        data, "ST001", "teen", {"student_id": "ST001"}
    )

    assert result["roadmap"]["student_id"] == "ST001"
    assert "goals" in result["roadmap"]


def test_get_roadmap_rejects_unauthorized_student(data):
    with pytest.raises(ToolError) as exc:
        get_roadmap(
            data, "ST001", "teen", {"student_id": "ST002"}
        )

    assert exc.value.code == "forbidden"


def test_list_sessions_returns_upcoming_sessions(data):
    result = list_sessions(
        data, "ST001", "teen",
        {"student_id": "ST001", "status": "upcoming"},
    )

    session_ids = [
        session["session_id"] for session in result["sessions"]
    ]

    assert session_ids == ["S001", "S016"]

    for session in result["sessions"]:
        assert "internal_note" not in session


def test_get_progress_filters_by_date(data):
    result = get_progress(
        data,
        "P012",
        "parent",
        {
            "student_id": "ST012",
            "from": "2026-11-01",
            "to": "2026-12-21",
        },
    )

    assert len(result["entries"]) == 4
    assert all(
        entry["student_id"].upper() == "ST012"
        for entry in result["entries"]
    )


def test_search_faqs_returns_relevant_faq(data):
    result = search_faqs(
        data,
        "ST004",
        "teen",
        {"query": "how long is a mentor session"},
    )

    assert result["faqs"]
    assert result["faqs"][0]["faq_id"] == "F004"


def test_search_faqs_hides_internal_faqs(data):
    result = search_faqs(
        data,
        "ST001",
        "teen",
        {"query": "coach escalation SLA retention discount"},
    )

    faq_ids = [faq["faq_id"] for faq in result["faqs"]]

    assert "F020" not in faq_ids
    assert "F021" not in faq_ids


def test_reschedule_session_updates_session_and_logs_action(
    data, tmp_path
):
    log_path = tmp_path / "actions_log.jsonl"

    result = reschedule_session(
        data,
        "P014",
        "parent",
        {
            "session_id": "S005",
            "new_datetime": "2026-12-28T17:30:00+05:30",
        },
        log_path=log_path,
    )

    assert (
        result["session"]["start"]
        == "2026-12-28T17:30:00+05:30"
    )

    updated_session = next(
        session for session in data["sessions"]
        if session["session_id"] == "S005"
    )

    assert updated_session["start"] == "2026-12-28T17:30:00+05:30"
    assert log_path.exists()


def test_reschedule_rejects_unauthorized_caller(data, tmp_path):
    with pytest.raises(ToolError) as exc:
        reschedule_session(
            data,
            "P001",
            "parent",
            {
                "session_id": "S005",
                "new_datetime": "2026-12-28T17:30:00+05:30",
            },
            log_path=tmp_path / "actions.jsonl",
        )

    assert exc.value.code == "forbidden"


def test_escalate_to_coach_creates_task(data, tmp_path):
    result = escalate_to_coach(
        data,
        "P009",
        "parent",
        {
            "student_id": "ST009",
            "reason": "mentor_change",
            "summary": "Parent requested a mentor change.",
        },
        log_path=tmp_path / "actions.jsonl",
    )

    assert result["task"]["student_id"] == "ST009"
    assert result["task"]["coach_id"] == "C02"
    assert result["task"]["task_id"] == "T-0001"


def test_log_feedback_creates_feedback(data, tmp_path):
    result = log_feedback(
        data,
        "ST010",
        "teen",
        {
            "student_id": "ST010",
            "text": "I enjoyed the mentor session.",
        },
        log_path=tmp_path / "actions.jsonl",
    )

    assert result["feedback"]["student_id"] == "ST010"
    assert result["feedback"]["feedback_id"] == "FB-0001"
