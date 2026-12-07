from __future__ import annotations

from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, model_validator


class ChatMessage(BaseModel):
    role: str
    content: str


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1)
    session_id: UUID | None = None
    document_ids: list[UUID] = Field(default_factory=list)
    stream: bool = True
    temperature: float = 0.7
    guided: bool = False


class ChatResponse(BaseModel):
    status: str = "ok"
    content: str | None = None
    error: str | None = None


class ChatMessageFeedback(BaseModel):
    rating: Literal["up", "down"]


class GuidedTurnRequest(BaseModel):
    issue: str = Field(..., min_length=1, max_length=240)
    denial: Literal["Yes", "No", "I'm not sure"] | None = None
    message: str = Field(..., min_length=1, max_length=2000)
    session_id: UUID | None = None
    document_ids: list[UUID] = Field(default_factory=list)


class GuidedTurnResult(BaseModel):
    kind: Literal["question", "complete"]
    input_mode: Literal["choice", "text", "both", "none"]
    text: str = Field(..., min_length=1, max_length=4000)
    options: list[str] = Field(default_factory=list, max_length=7)

    @model_validator(mode="after")
    def validate_options_for_kind(self):
        if self.kind == "question":
            if self.input_mode in {"choice", "both"} and len(self.options) < 2:
                raise ValueError("Choice-based questions must provide at least two options")
            if self.input_mode == "text" and self.options:
                raise ValueError("Text questions cannot provide choice options")
            if self.input_mode == "none":
                raise ValueError("A guided question must allow a user response")
        if self.kind == "complete" and (self.input_mode != "none" or self.options):
            raise ValueError("A completed guided response cannot request a user response")
        if any(not option.strip() for option in self.options):
            raise ValueError("Guided options cannot be empty")
        return self


class RegisterRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=32, pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
    password: str = Field(..., min_length=10, max_length=128)


class LoginRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=32, pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
    password: str = Field(..., min_length=1, max_length=128)


class ProfileUpdate(BaseModel):
    display_name: str = Field(..., min_length=1, max_length=80)


class PasswordUpdate(BaseModel):
    current_password: str = Field(..., min_length=1, max_length=128)
    new_password: str = Field(..., min_length=10, max_length=128)


class RecoveryRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=32, pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
    recovery_code: str = Field(..., min_length=32, max_length=128)
    new_password: str = Field(..., min_length=10, max_length=128)


class RecoveryCodeRequest(BaseModel):
    current_password: str = Field(..., min_length=1, max_length=128)
