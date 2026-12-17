
import json

from src.action_logger import (
    append_action,
    read_action_log,
    clear_action_log,
)


def test_append_action_creates_log(tmp_path):
    log_file = tmp_path / "actions_log.jsonl"

    record = append_action(
        action="log_feedback",
        caller_id="ST010",
        role="teen",
        details={
            "student_id": "ST010",
            "text": "The session was helpful.",
        },
        timestamp="2026-12-21T10:00:00+05:30",
        log_path=log_file,
    )

    assert record["action"] == "log_feedback"
    assert log_file.exists()


def test_action_is_stored_as_json_line(tmp_path):
    log_file = tmp_path / "actions_log.jsonl"

    append_action(
        action="log_feedback",
        caller_id="ST010",
        role="teen",
        details={"student_id": "ST010"},
        timestamp="2026-12-21T10:00:00+05:30",
        log_path=log_file,
    )

    lines = log_file.read_text(encoding="utf-8").splitlines()

    assert len(lines) == 1
    assert json.loads(lines[0])["action"] == "log_feedback"


def test_multiple_actions_are_appended(tmp_path):
    log_file = tmp_path / "actions_log.jsonl"

    for index in range(2):
        append_action(
            action="log_feedback",
            caller_id="ST010",
            role="teen",
            details={"entry": index},
            timestamp="2026-12-21T10:00:00+05:30",
            log_path=log_file,
        )

    records = read_action_log(log_file)

    assert len(records) == 2


def test_read_empty_log(tmp_path):
    log_file = tmp_path / "missing.jsonl"

    assert read_action_log(log_file) == []


def test_clear_action_log(tmp_path):
    log_file = tmp_path / "actions_log.jsonl"

    append_action(
        action="log_feedback",
        caller_id="ST010",
        role="teen",
        details={},
        timestamp="2026-12-21T10:00:00+05:30",
        log_path=log_file,
    )

    clear_action_log(log_file)

    assert read_action_log(log_file) == []


def test_invalid_action_is_rejected(tmp_path):
    log_file = tmp_path / "actions_log.jsonl"

    try:
        append_action(
            action="",
            caller_id="ST010",
            role="teen",
            details={},
            timestamp="2026-12-21T10:00:00+05:30",
            log_path=log_file,
        )
        assert False, "Expected ValueError"
    except ValueError:
        pass
