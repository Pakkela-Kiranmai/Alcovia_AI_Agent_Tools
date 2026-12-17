
import json
from pathlib import Path
from typing import Any

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from src.action_logger import ACTION_LOG_PATH, clear_action_log
from src.data_loader import load_all_data
from src.schemas import ToolRequest
from src.tools import TOOL_HANDLERS, ToolError


BASE_DIR = Path(__file__).resolve().parent.parent
RUNTIME_PATH = BASE_DIR / "runtime_state.json"

app = FastAPI(
    title="Alcovia AI Agent Tools",
    description=(
        "A privacy-aware HTTP tool service for student roadmaps, "
        "sessions, progress, FAQs, and coach support actions."
    ),
    version="1.0.0",
)

# Load the original synthetic dataset.
DATA = load_all_data()


def load_runtime_state() -> None:
    """Restore persisted session changes after a server restart."""

    if not RUNTIME_PATH.exists():
        return

    try:
        with RUNTIME_PATH.open("r", encoding="utf-8") as file:
            runtime = json.load(file)

        sessions = runtime.get("sessions")

        if isinstance(sessions, list):
            DATA["sessions"] = sessions

    except (json.JSONDecodeError, OSError, AttributeError):
        # Fall back to the original dataset if runtime state is invalid.
        DATA["sessions"] = load_all_data()["sessions"]


def save_runtime_state() -> None:
    """Persist mutable session data without changing source datasets."""

    temporary_path = RUNTIME_PATH.with_suffix(".tmp")

    with temporary_path.open("w", encoding="utf-8") as file:
        json.dump(
            {"sessions": DATA["sessions"]},
            file,
            ensure_ascii=False,
            indent=2,
        )

    temporary_path.replace(RUNTIME_PATH)


load_runtime_state()


TOOL_METADATA = {
    "list_students": {
        "description": (
            "List only the students accessible to the authenticated caller. "
            "Parents see their linked students, coaches see assigned students, "
            "and teens see only themselves. An optional name performs a "
            "case-insensitive partial match."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "name": {
                    "type": "string",
                    "description": "Optional partial student-name filter.",
                }
            },
            "additionalProperties": False,
        },
    },
    "get_roadmap": {
        "description": (
            "Retrieve the personal roadmap for one student the caller is "
            "authorized to access. Returns goals, milestones, statuses, "
            "and due dates. A missing roadmap returns not_found."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "student_id": {
                    "type": "string",
                    "description": "The student's ID.",
                }
            },
            "required": ["student_id"],
            "additionalProperties": False,
        },
    },
    "list_sessions": {
        "description": (
            "List a student's sessions after checking caller access. "
            "Use status upcoming for future scheduled sessions, past for "
            "sessions at or before the configured business time, or omitted "
            "for sessions explicitly marked omitted. Results are ordered "
            "by start time. Internal notes are never returned."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "student_id": {
                    "type": "string",
                    "description": "The student's ID.",
                },
                "status": {
                    "type": "string",
                    "enum": ["upcoming", "past", "omitted"],
                    "description": "Which group of sessions to retrieve.",
                },
            },
            "required": ["student_id", "status"],
            "additionalProperties": False,
        },
    },
    "get_progress": {
        "description": (
            "Retrieve progress log entries for an authorized student. "
            "Optional inclusive date filters accept YYYY-MM-DD or DD/MM/YYYY. "
            "Results are ordered from oldest to newest."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "student_id": {
                    "type": "string",
                    "description": "The student's ID.",
                },
                "from": {
                    "type": "string",
                    "description": "Optional inclusive start date.",
                },
                "to": {
                    "type": "string",
                    "description": "Optional inclusive end date.",
                },
            },
            "required": ["student_id"],
            "additionalProperties": False,
        },
    },
    "search_faqs": {
        "description": (
            "Search FAQs using relevant words from the question. "
            "Only FAQs permitted for the caller's role are returned. "
            "Internal-only FAQs are restricted to coaches. For duplicate "
            "questions, the newest published answer takes precedence."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "Natural-language FAQ search query.",
                }
            },
            "required": ["query"],
            "additionalProperties": False,
        },
    },
    "reschedule_session": {
        "description": (
            "Reschedule an authorized student's scheduled session. "
            "The new_datetime must be a future ISO 8601 datetime with "
            "a timezone. Enforces the current 12-hour notice rule and "
            "maximum of three reschedules per student per month. "
            "Successful changes are logged and persist across restarts. "
            "No external message is sent."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "session_id": {
                    "type": "string",
                    "description": "The session to reschedule.",
                },
                "new_datetime": {
                    "type": "string",
                    "description": (
                        "New ISO 8601 date and time with timezone."
                    ),
                },
            },
            "required": ["session_id", "new_datetime"],
            "additionalProperties": False,
        },
    },
    "escalate_to_coach": {
        "description": (
            "Create a logged escalation task for the assigned coach of an "
            "authorized student. Requires a reason and concise summary. "
            "This records a task only; it does not send an external message."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "student_id": {
                    "type": "string",
                    "description": "The student's ID.",
                },
                "reason": {
                    "type": "string",
                    "description": "Reason for escalation.",
                },
                "summary": {
                    "type": "string",
                    "description": "Concise explanation for the coach.",
                },
            },
            "required": ["student_id", "reason", "summary"],
            "additionalProperties": False,
        },
    },
    "log_feedback": {
        "description": (
            "Record feedback submitted by an authorized student or parent "
            "for a student they can access. The feedback is stored in the "
            "action log. No external message is sent."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "student_id": {
                    "type": "string",
                    "description": "The student's ID.",
                },
                "text": {
                    "type": "string",
                    "description": "Feedback text to record.",
                },
            },
            "required": ["student_id", "text"],
            "additionalProperties": False,
        },
    },
}


@app.exception_handler(RequestValidationError)
async def request_validation_handler(request, exc):
    return JSONResponse(
        status_code=400,
        content={
            "ok": False,
            "error": {
                "code": "invalid_request",
                "message": "The request body is invalid.",
            },
        },
    )


@app.get("/")
def root():
    return {
        "service": "Alcovia AI Agent Tools",
        "status": "running",
        "tools_endpoint": "GET /tools",
        "execution_endpoint": "POST /tools/{tool_name}",
    }


@app.get("/health")
def health():
    return {"status": "healthy"}


@app.get("/tools")
def get_tools():
    """Return model-readable tool descriptions and argument schemas."""

    return {
        "tools": [
            {
                "name": name,
                "description": metadata["description"],
                "parameters": metadata["parameters"],
            }
            for name, metadata in TOOL_METADATA.items()
        ]
    }


@app.post("/tools/{tool_name}")
def execute_tool(tool_name: str, request: ToolRequest):
    if tool_name not in TOOL_HANDLERS:
        return JSONResponse(
            status_code=404,
            content={
                "ok": False,
                "error": {
                    "code": "not_found",
                    "message": f"Unknown tool: {tool_name}.",
                },
            },
        )

    handler = TOOL_HANDLERS[tool_name]

    try:
        # Action tools receive the action-log path explicitly.
        if tool_name in {
            "reschedule_session",
            "escalate_to_coach",
            "log_feedback",
        }:
            result = handler(
                DATA,
                request.caller_id,
                request.role,
                request.args,
                log_path=ACTION_LOG_PATH,
            )
        else:
            result = handler(
                DATA,
                request.caller_id,
                request.role,
                request.args,
            )

        if tool_name == "reschedule_session":
            save_runtime_state()

        return {"ok": True, "data": result}

    except ToolError as exc:
        status_codes = {
            "forbidden": 403,
            "not_found": 404,
            "invalid_request": 400,
            "needs_clarification": 400,
        }

        return JSONResponse(
            status_code=status_codes.get(exc.code, 400),
            content={
                "ok": False,
                "error": {
                    "code": exc.code,
                    "message": exc.message,
                },
            },
        )

    except Exception:
        # Do not expose stack traces, private data, or internal notes.
        return JSONResponse(
            status_code=500,
            content={
                "ok": False,
                "error": {
                    "code": "invalid_request",
                    "message": "An unexpected internal error occurred.",
                },
            },
        )


@app.post("/reset")
def reset_data():
    """Restore original data and clear all recorded actions."""

    global DATA

    DATA = load_all_data()
    clear_action_log()

    if RUNTIME_PATH.exists():
        RUNTIME_PATH.unlink()

    return {
        "ok": True,
        "data": {
            "message": "Original dataset restored and action log cleared."
        },
    }
