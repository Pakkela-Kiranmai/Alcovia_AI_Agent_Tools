# Alcovia SDE Intern Take-Home

Take-home assignment for the SDE Intern (AI Agents & Internal Systems) role at Alcovia.

- [ASSIGNMENT.md](ASSIGNMENT.md): the brief. Start here.
- `data/`: the dataset you build on.

Do not open pull requests against this repo. Build in your own repository and send us the link.

---

# Student Support Agent Tools

A FastAPI-based HTTP service that exposes eight structured tools for student, parent, and coach workflows. The service uses the provided synthetic Alcovia dataset and enforces role-based access control.

## Features

- Eight HTTP-accessible tools for student information, roadmaps, sessions, progress, FAQs, rescheduling, coach escalation, and feedback.
- Role-based access control for teens, parents, and coaches.
- Privacy-aware responses that prevent exposure of internal notes and restricted FAQs.
- Persistent session updates across API calls.
- JSONL action logging for successful actions.
- Consistent success and error response formats.
- Reset endpoint for restoring the original dataset and clearing action history.

## Technology Stack

- Python 3.12+
- FastAPI
- Uvicorn
- Pydantic
- Pytest
- HTTPX
- uv

## Project Structure

```text
Alcovia_AI_Agent_Tools/
├── data/
├── src/
│   ├── __init__.py
│   ├── main.py
│   ├── data_loader.py
│   ├── permissions.py
│   ├── schemas.py
│   ├── action_logger.py
│   └── tools.py
├── tests/
│   ├── test_api.py
│   ├── test_tools.py
│   ├── test_permissions.py
│   ├── test_schemas.py
│   └── test_action_logger.py
├── .gitignore
├── pyproject.toml
├── uv.lock
├── README.md
└── ASSIGNMENT.md
```

## Setup and Installation

### 1. Clone the repository

```bash
git clone https://github.com/Pakkela-Kiranmai/Alcovia_AI_Agent_Tools.git
cd Alcovia_AI_Agent_Tools
```

### 2. Install dependencies

```bash
uv sync
```

### 3. Start the API server

```bash
uv run uvicorn src.main:app --reload
```

The API will be available at:

```text
http://127.0.0.1:8000
```

Interactive API documentation:

```text
http://127.0.0.1:8000/docs
```

## API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | `/` | Service information |
| GET | `/health` | Health check |
| GET | `/tools` | Available tools and argument schemas |
| POST | `/tools/{tool_name}` | Execute a tool |
| POST | `/reset` | Restore original data and clear action history |

## Available Tools

| Tool | Description |
|---|---|
| `list_students` | List students accessible to the caller, with optional name filtering. |
| `get_roadmap` | Retrieve an accessible student's roadmap. |
| `list_sessions` | Retrieve upcoming, past, or omitted sessions. |
| `get_progress` | Retrieve progress records within an optional date range. |
| `search_faqs` | Search FAQs with role-based visibility filtering. |
| `reschedule_session` | Reschedule an eligible session after validating permissions and business rules. |
| `escalate_to_coach` | Create a coach escalation task. |
| `log_feedback` | Record feedback from a student or parent. |

## Example API Request

**Endpoint**

```http
POST /tools/list_students
Content-Type: application/json
```

**Request body**

```json
{
  "caller_id": "P007",
  "role": "parent",
  "args": {
    "name": "student"
  }
}
```

**Successful response format**

```json
{
  "ok": true,
  "data": {}
}
```

The actual `data` contents depend on the requested tool.

**Error response format**

```json
{
  "ok": false,
  "error": {
    "code": "forbidden",
    "message": "Access denied."
  }
}
```

Supported error codes:

- `forbidden`
- `not_found`
- `invalid_request`
- `needs_clarification`

## Access Control and Privacy

The service applies role-based access checks:

- **Teen:** Can access their own student information.
- **Parent:** Can access only students linked to their parent account.
- **Coach:** Can access only students assigned to them.

Additional safeguards:

- Internal session notes are never included in family-facing session responses.
- Internal-only FAQs are excluded from teen and parent searches.
- Sensitive student and contact information is not unnecessarily exposed.
- User-provided and dataset text is treated as data, not executable instructions.

## Business Rules and Data Handling

- Business date and time calculations use the `now` value provided in `data/meta.json`.
- Date values are normalized to support inconsistent source formats.
- Session rescheduling validates authorization, session status, notice period, monthly rescheduling limits, and scheduling conflicts.
- Successful actions are recorded in `actions_log.jsonl`.
- Session changes persist across API calls through runtime state.
- The reset endpoint restores the original dataset and clears the action log.

Action tools do not send external messages or perform external side effects.

## Running Tests

Run the automated test suite:

```bash
uv run python -m pytest tests/ -v
```

The implementation currently passes **41 automated tests** covering:

- API endpoints and response formats
- Tool functionality and validation
- Role-based permissions
- Request schemas
- Action logging

## Scope

This project implements structured backend tools for an agent-oriented student support system. It does not require a frontend, an external messaging integration, or a live AI model.

---

Developed as part of the Alcovia SDE Intern Take-Home Assignment.
