
import json
from pathlib import Path
from typing import Any


# Project root directory
BASE_DIR = Path(__file__).resolve().parent.parent

# Persistent action log file
ACTION_LOG_PATH = BASE_DIR / "actions_log.jsonl"


def append_action(
    action: str,
    caller_id: str,
    role: str,
    details: dict[str, Any],
    timestamp: str,
    log_path: Path = ACTION_LOG_PATH,
) -> dict:
    """
    Append one successful action to the JSON Lines log.

    The timestamp must be supplied by the application using
    meta.json's 'now' value. This function does not use the
    system clock.
    """

    if not action or not action.strip():
        raise ValueError("Action name cannot be empty.")

    if not caller_id or not caller_id.strip():
        raise ValueError("Caller ID cannot be empty.")

    if not timestamp or not timestamp.strip():
        raise ValueError("Timestamp cannot be empty.")

    record = {
        "action": action,
        "caller_id": caller_id,
        "role": role,
        "timestamp": timestamp,
        "details": details,
    }

    log_path = Path(log_path)
    log_path.parent.mkdir(parents=True, exist_ok=True)

    with log_path.open("a", encoding="utf-8") as file:
        file.write(json.dumps(record, ensure_ascii=False) + "\n")

    return record


def read_action_log(
    log_path: Path = ACTION_LOG_PATH,
) -> list[dict]:
    """Read all valid action records from the JSON Lines file."""

    log_path = Path(log_path)

    if not log_path.exists():
        return []

    records = []

    with log_path.open("r", encoding="utf-8") as file:
        for line_number, line in enumerate(file, start=1):
            if not line.strip():
                continue

            try:
                records.append(json.loads(line))
            except json.JSONDecodeError as exc:
                raise ValueError(
                    f"Invalid JSON in action log at line {line_number}."
                ) from exc

    return records


def clear_action_log(
    log_path: Path = ACTION_LOG_PATH,
) -> None:
    """Clear the action log, creating an empty file if necessary."""

    log_path = Path(log_path)
    log_path.parent.mkdir(parents=True, exist_ok=True)
    log_path.write_text("", encoding="utf-8")
