
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ToolRequest(BaseModel):
    """Standard request format for every tool."""

    model_config = ConfigDict(extra="forbid")

    caller_id: str = Field(
        ...,
        min_length=1,
        description="Authenticated caller ID, such as ST001, P001, or C01.",
    )

    role: Literal["teen", "parent", "coach"] = Field(
        ...,
        description="Authenticated caller role.",
    )

    args: dict[str, Any] = Field(
        ...,
        description="Arguments required by the selected tool.",
    )

    @field_validator("caller_id")
    @classmethod
    def validate_caller_id(cls, value: str) -> str:
        value = value.strip()

        if not value:
            raise ValueError("caller_id cannot be empty.")

        return value


class SuccessResponse(BaseModel):
    """Standard successful tool response."""

    ok: Literal[True] = True
    data: Any


class ErrorDetail(BaseModel):
    """Details describing a failed request."""

    code: Literal[
        "forbidden",
        "not_found",
        "invalid_request",
        "needs_clarification",
    ]
    message: str


class ErrorResponse(BaseModel):
    """Standard error response."""

    ok: Literal[False] = False
    error: ErrorDetail
