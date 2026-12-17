
import copy
import re
from datetime import datetime
from pathlib import Path
from typing import Any

from src.action_logger import append_action, read_action_log
from src.permissions import (
    PermissionDenied,
    get_accessible_student_ids,
    require_student_access,
)


class ToolError(Exception):
    """An application error with an API-safe error code."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


def _validate_args(
    args: dict,
    required: set[str],
    optional: set[str] | None = None,
) -> None:
    """Reject missing and unexpected tool arguments."""

    if not isinstance(args, dict):
        raise ToolError("invalid_request", "args must be a JSON object.")

    optional = optional or set()
    allowed = required | optional

    missing = required - set(args)
    extra = set(args) - allowed

    if missing:
        raise ToolError(
            "needs_clarification",
            f"Missing required argument(s): {', '.join(sorted(missing))}.",
        )

    if extra:
        raise ToolError(
            "invalid_request",
            f"Unexpected argument(s): {', '.join(sorted(extra))}.",
        )


def _required_text(args: dict, key: str) -> str:
    value = args.get(key)

    if not isinstance(value, str) or not value.strip():
        raise ToolError(
            "invalid_request",
            f"'{key}' must be a non-empty string.",
        )

    return value.strip()


def _business_now(data: dict) -> datetime:
    """Read the business clock from meta.json."""

    try:
        value = datetime.fromisoformat(data["meta"]["now"])
        if value.tzinfo is None:
            raise ValueError("Timezone is missing.")
        return value
    except (KeyError, TypeError, ValueError) as exc:
        raise ToolError(
            "invalid_request",
            "The configured business date is invalid.",
        ) from exc


def _parse_datetime(value: str) -> datetime:
    try:
        result = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if result.tzinfo is None:
            raise ValueError("Timezone is required.")
        return result
    except (TypeError, ValueError) as exc:
        raise ToolError(
            "invalid_request",
            "Datetime must be ISO 8601 and include a timezone.",
        ) from exc


def _parse_progress_date(value: str) -> datetime:
    """Support both ISO dates and DD/MM/YYYY dataset values."""

    if not isinstance(value, str):
        raise ValueError("Invalid progress date.")

    try:
        return datetime.strptime(value, "%Y-%m-%d")
    except ValueError:
        return datetime.strptime(value, "%d/%m/%Y")


def _safe_session(session: dict) -> dict:
    """Return only fields that are safe for the caller."""

    return {
        "session_id": session.get("session_id"),
        "student_id": session.get("student_id"),
        "type": session.get("type"),
        "mentor_name": session.get("mentor_name"),
        "start": session.get("start"),
        "duration_min": session.get("duration_min"),
        "status": session.get("status"),
        "summary": session.get("summary_for_family") or None,
    }


def _record_action(
    action: str,
    caller_id: str,
    role: str,
    details: dict,
    data: dict,
    log_path: Path | None = None,
) -> None:
    kwargs = {
        "action": action,
        "caller_id": caller_id,
        "role": role,
        "details": details,
        "timestamp": data["meta"]["now"],
    }

    if log_path is not None:
        kwargs["log_path"] = log_path

    append_action(**kwargs)


def _next_id(prefix: str, action: str, log_path: Path | None) -> str:
    """Generate sequential IDs from the action log."""

    records = (
        read_action_log(log_path)
        if log_path is not None
        else read_action_log()
    )

    highest = 0

    for record in records:
        if record.get("action") != action:
            continue

        details = record.get("details", {})
        value = details.get("generated_id", "")

        if isinstance(value, str) and value.startswith(prefix):
            try:
                highest = max(highest, int(value[len(prefix):]))
            except ValueError:
                continue

    return f"{prefix}{highest + 1:04d}"


def list_students(
    data: dict,
    caller_id: str,
    role: str,
    args: dict,
) -> dict:
    _validate_args(args, set(), {"name"})

    try:
        accessible_ids = get_accessible_student_ids(
            data, caller_id, role
        )
    except PermissionDenied as exc:
        raise ToolError("forbidden", str(exc)) from exc

    name_filter = args.get("name")

    if name_filter is not None and (
        not isinstance(name_filter, str) or not name_filter.strip()
    ):
        raise ToolError(
            "invalid_request",
            "'name' must be a non-empty string when provided.",
        )

    students = []

    for student in data["students"]:
        if student["student_id"] not in accessible_ids:
            continue

        if name_filter and name_filter.strip().casefold() not in (
            student.get("name", "").casefold()
        ):
            continue

        students.append({
            "student_id": student["student_id"],
            "name": student["name"],
            "grade": student.get("grade"),
            "coach_id": student.get("coach_id"),
            "status": student.get("status"),
        })

    return {"students": students}


def get_roadmap(
    data: dict,
    caller_id: str,
    role: str,
    args: dict,
) -> dict:
    _validate_args(args, {"student_id"})
    student_id = _required_text(args, "student_id").upper()

    try:
        require_student_access(data, caller_id, role, student_id)
    except PermissionDenied as exc:
        raise ToolError("forbidden", str(exc)) from exc

    roadmap = next(
        (
            item for item in data["roadmaps"]
            if item.get("student_id", "").upper() == student_id
        ),
        None,
    )

    if roadmap is None:
        raise ToolError(
            "not_found",
            "No roadmap was found for this student.",
        )

    return {"roadmap": copy.deepcopy(roadmap)}


def list_sessions(
    data: dict,
    caller_id: str,
    role: str,
    args: dict,
) -> dict:
    _validate_args(args, {"student_id", "status"})

    student_id = _required_text(args, "student_id").upper()
    status_filter = _required_text(args, "status").lower()

    if status_filter not in {"upcoming", "past", "omitted"}:
        raise ToolError(
            "invalid_request",
            "status must be upcoming, past, or omitted.",
        )

    try:
        require_student_access(data, caller_id, role, student_id)
    except PermissionDenied as exc:
        raise ToolError("forbidden", str(exc)) from exc

    now = _business_now(data)
    results = []

    for session in data["sessions"]:
        if session.get("student_id", "").upper() != student_id:
            continue

        session_status = session.get("status", "").lower()

        if status_filter == "omitted":
            if session_status != "omitted":
                continue

        else:
            try:
                start = _parse_datetime(session["start"])
            except (KeyError, ToolError):
                continue

            if start <= now:
                start = start.astimezone(now.tzinfo)
            else:
                start = start.astimezone(now.tzinfo)

            if status_filter == "upcoming":
                if start <= now or session_status != "scheduled":
                    continue
            elif status_filter == "past":
                if start > now or session_status == "cancelled":
                    continue

        results.append(session)

    results.sort(
        key=lambda item: _parse_datetime(item["start"]).astimezone(
            now.tzinfo
        )
    )

    return {
        "sessions": [_safe_session(item) for item in results]
    }


def get_progress(
    data: dict,
    caller_id: str,
    role: str,
    args: dict,
) -> dict:
    _validate_args(
        args,
        {"student_id"},
        {"from", "to"},
    )

    student_id = _required_text(args, "student_id").upper()

    try:
        require_student_access(data, caller_id, role, student_id)
    except PermissionDenied as exc:
        raise ToolError("forbidden", str(exc)) from exc

    from_date = None
    to_date = None

    try:
        if args.get("from") is not None:
            from_date = _parse_progress_date(args["from"])

        if args.get("to") is not None:
            to_date = _parse_progress_date(args["to"])
    except (ValueError, TypeError) as exc:
        raise ToolError(
            "invalid_request",
            "Progress date filters must use YYYY-MM-DD or DD/MM/YYYY.",
        ) from exc

    if from_date and to_date and from_date > to_date:
        raise ToolError(
            "invalid_request",
            "'from' cannot be later than 'to'.",
        )

    entries = []

    for item in data["progress_logs"]:
        if item.get("student_id", "").upper() != student_id:
            continue

        try:
            parsed_date = _parse_progress_date(item["date"])
        except (ValueError, TypeError):
            continue

        if from_date and parsed_date < from_date:
            continue

        if to_date and parsed_date > to_date:
            continue

        entries.append((parsed_date, item))

    entries.sort(key=lambda pair: pair[0])

    return {
        "entries": [
            {
                "log_id": item["log_id"],
                "student_id": student_id,
                "date": item["date"],
                "text": item.get("text", ""),
            }
            for _, item in entries
        ]
    }



def search_faqs(
    data: dict,
    caller_id: str,
    role: str,
    args: dict,
) -> dict:
    _validate_args(args, {"query"})
    query = _required_text(args, "query")

    if role not in {"teen", "parent", "coach"}:
        raise ToolError("forbidden", "Unsupported caller role.")

    # Remove common words that do not help identify an FAQ.
    stop_words = {
        "a", "an", "and", "are", "as", "at", "be", "can",
        "do", "does", "for", "from", "how", "i", "in",
        "is", "it", "me", "my", "of", "on", "or", "the",
        "to", "was", "what", "when", "where", "who",
        "why", "with", "would", "you", "your",
    }

    tokenize = lambda value: set(
        re.findall(r"[a-z0-9]+", value.casefold())
    )

    query_words = tokenize(query) - stop_words

    if not query_words:
        raise ToolError(
            "needs_clarification",
            "Please provide a meaningful FAQ search query.",
        )

    matches = []

    for faq in data["faqs"]:
        audience = faq.get("audience", "").lower()

        # Internal FAQs are only visible to coaches.
        if audience == "internal" and role != "coach":
            continue

        if audience not in {"all", role, "internal"}:
            continue

        question = faq.get("question", "")
        answer = faq.get("answer", "")
        category = faq.get("category", "")

        question_words = tokenize(question) - stop_words
        answer_words = tokenize(answer) - stop_words
        category_words = tokenize(category) - stop_words

        # Give question matches more importance than answer matches.
        question_score = len(query_words & question_words) * 3
        category_score = len(query_words & category_words) * 2
        answer_score = len(query_words & answer_words)

        score = question_score + category_score + answer_score

        # Ignore weak matches, such as a single common word in an answer.
        if score < 2:
            continue

        # Reward an exact phrase match in the FAQ question.
        normalized_query = " ".join(
            re.findall(r"[a-z0-9]+", query.casefold())
        )
        normalized_question = " ".join(
            re.findall(r"[a-z0-9]+", question.casefold())
        )

        if normalized_query and normalized_query in normalized_question:
            score += 5

        matches.append((score, faq))

    # For duplicate questions, retain the newest version.
    best_by_question = {}

    for score, faq in matches:
        key = faq.get("question", "").casefold()
        existing = best_by_question.get(key)

        if existing is None or (
            score,
            faq.get("updated_at", ""),
        ) > (
            existing[0],
            existing[1].get("updated_at", ""),
        ):
            best_by_question[key] = (score, faq)

    # Highest relevance first, newest FAQ first for equal scores.
    final_matches = sorted(
        best_by_question.values(),
        key=lambda pair: (
            -pair[0],
            pair[1].get("updated_at", ""),
        ),
    )

    return {
        "faqs": [
            {
                "faq_id": faq["faq_id"],
                "question": faq["question"],
                "answer": faq["answer"],
                "category": faq.get("category"),
                "updated_at": faq.get("updated_at"),
            }
            for _, faq in final_matches[:10]
        ]
    }


def reschedule_session(
    data: dict,
    caller_id: str,
    role: str,
    args: dict,
    log_path: Path | None = None,
) -> dict:
    _validate_args(args, {"session_id", "new_datetime"})

    session_id = _required_text(args, "session_id")
    new_datetime_text = _required_text(args, "new_datetime")
    new_datetime = _parse_datetime(new_datetime_text)

    now = _business_now(data)

    if new_datetime <= now:
        raise ToolError(
            "invalid_request",
            "The new session time must be in the future.",
        )

    session = next(
        (
            item for item in data["sessions"]
            if item.get("session_id") == session_id
        ),
        None,
    )

    if session is None:
        raise ToolError("not_found", "Session not found.")

    student_id = session["student_id"]

    try:
        require_student_access(data, caller_id, role, student_id)
    except PermissionDenied as exc:
        raise ToolError("forbidden", str(exc)) from exc

    if session.get("status") != "scheduled":
        raise ToolError(
            "invalid_request",
            "Only scheduled sessions can be rescheduled.",
        )

    old_datetime = _parse_datetime(session["start"])

    # The current published policy is F017:
    # at least 12 hours' notice, maximum 3 reschedules/month.
    if old_datetime <= now:
        raise ToolError(
            "invalid_request",
            "A session that has already started or passed cannot be rescheduled.",
        )

    if (old_datetime - now).total_seconds() < 12 * 60 * 60:
        raise ToolError(
            "invalid_request",
            "Rescheduling requires at least 12 hours' notice.",
        )

    records = (
        read_action_log(log_path)
        if log_path is not None
        else read_action_log()
    )

    month_key = now.strftime("%Y-%m")

    monthly_count = 0

    for record in records:
        if record.get("action") != "reschedule_session":
            continue

        details = record.get("details", {})

        if details.get("student_id") != student_id:
            continue

        try:
            logged_at = datetime.fromisoformat(record["timestamp"])
        except (KeyError, TypeError, ValueError):
            continue

        if logged_at.strftime("%Y-%m") == month_key:
            monthly_count += 1

    if monthly_count >= 3:
        raise ToolError(
            "invalid_request",
            "This student has reached the monthly reschedule limit.",
        )

    # Do not allow a reschedule to collide with another scheduled
    # session belonging to the same student.
    new_start = new_datetime.astimezone(now.tzinfo)
    new_end = new_start.timestamp() + (
        session.get("duration_min", 0) * 60
    )

    for other in data["sessions"]:
        if other["session_id"] == session_id:
            continue

        if (
            other.get("student_id") != student_id
            or other.get("status") != "scheduled"
        ):
            continue

        other_start = _parse_datetime(other["start"]).astimezone(
            now.tzinfo
        )
        other_end = other_start.timestamp() + (
            other.get("duration_min", 0) * 60
        )

        if (
            new_start.timestamp() < other_end
            and new_end > other_start.timestamp()
        ):
            raise ToolError(
                "invalid_request",
                "The new time overlaps another scheduled session.",
            )

    previous_start = session["start"]
    session["start"] = new_datetime.isoformat()

    try:
        _record_action(
            action="reschedule_session",
            caller_id=caller_id,
            role=role,
            details={
                "session_id": session_id,
                "student_id": student_id,
                "old_datetime": previous_start,
                "new_datetime": session["start"],
            },
            data=data,
            log_path=log_path,
        )
    except Exception:
        # Roll back the in-memory change if logging fails.
        session["start"] = previous_start
        raise

    return {"session": _safe_session(session)}


def escalate_to_coach(
    data: dict,
    caller_id: str,
    role: str,
    args: dict,
    log_path: Path | None = None,
) -> dict:
    _validate_args(args, {"student_id", "reason", "summary"})

    student_id = _required_text(args, "student_id").upper()
    reason = _required_text(args, "reason")
    summary = _required_text(args, "summary")

    try:
        student = require_student_access(
            data, caller_id, role, student_id
        )
    except PermissionDenied as exc:
        raise ToolError("forbidden", str(exc)) from exc

    task_id = _next_id("T-", "escalate_to_coach", log_path)

    task = {
        "task_id": task_id,
        "student_id": student_id,
        "coach_id": student["coach_id"],
        "reason": reason,
    }

    _record_action(
        action="escalate_to_coach",
        caller_id=caller_id,
        role=role,
        details={
            **task,
            "summary": summary,
            "generated_id": task_id,
        },
        data=data,
        log_path=log_path,
    )

    return {"task": task}


def log_feedback(
    data: dict,
    caller_id: str,
    role: str,
    args: dict,
    log_path: Path | None = None,
) -> dict:
    _validate_args(args, {"student_id", "text"})

    student_id = _required_text(args, "student_id").upper()
    feedback_text = _required_text(args, "text")

    try:
        require_student_access(
            data, caller_id, role, student_id
        )
    except PermissionDenied as exc:
        raise ToolError("forbidden", str(exc)) from exc

    feedback_id = _next_id("FB-", "log_feedback", log_path)

    feedback = {
        "feedback_id": feedback_id,
        "student_id": student_id,
    }

    _record_action(
        action="log_feedback",
        caller_id=caller_id,
        role=role,
        details={
            **feedback,
            "text": feedback_text,
            "generated_id": feedback_id,
        },
        data=data,
        log_path=log_path,
    )

    return {"feedback": feedback}


TOOL_HANDLERS = {
    "list_students": list_students,
    "get_roadmap": get_roadmap,
    "list_sessions": list_sessions,
    "get_progress": get_progress,
    "search_faqs": search_faqs,
    "reschedule_session": reschedule_session,
    "escalate_to_coach": escalate_to_coach,
    "log_feedback": log_feedback,
}
