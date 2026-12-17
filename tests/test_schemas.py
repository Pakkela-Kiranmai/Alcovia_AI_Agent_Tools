
import pytest
from pydantic import ValidationError

from src.schemas import (
    ToolRequest,
    SuccessResponse,
    ErrorResponse,
)


def test_valid_tool_request():
    request = ToolRequest(
        caller_id="P001",
        role="parent",
        args={"student_id": "ST001"},
    )

    assert request.caller_id == "P001"
    assert request.role == "parent"


def test_caller_id_whitespace_is_removed():
    request = ToolRequest(
        caller_id=" P001 ",
        role="parent",
        args={},
    )

    assert request.caller_id == "P001"


def test_empty_caller_id_is_rejected():
    with pytest.raises(ValidationError):
        ToolRequest(
            caller_id="   ",
            role="parent",
            args={},
        )


def test_invalid_role_is_rejected():
    with pytest.raises(ValidationError):
        ToolRequest(
            caller_id="P001",
            role="admin",
            args={},
        )


def test_missing_args_is_rejected():
    with pytest.raises(ValidationError):
        ToolRequest(
            caller_id="P001",
            role="parent",
        )


def test_unexpected_request_field_is_rejected():
    with pytest.raises(ValidationError):
        ToolRequest(
            caller_id="P001",
            role="parent",
            args={},
            extra_field="unexpected",
        )


def test_success_response():
    response = SuccessResponse(
        data={"student_id": "ST001"}
    )

    assert response.ok is True
    assert response.data["student_id"] == "ST001"


def test_error_response():
    response = ErrorResponse(
        error={
            "code": "forbidden",
            "message": "Access denied.",
        }
    )

    assert response.ok is False
    assert response.error.code == "forbidden"
