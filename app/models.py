from __future__ import annotations

import re
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator, model_validator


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


def _normalize_email(value: str) -> str:
    email = value.strip().lower()
    if len(email) > 254 or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        raise ValueError("Enter a valid email address")
    return email


class HumanSupportInterestRequest(BaseModel):
    support_level: Literal["conversation", "document_review", "ongoing_guidance"]
    preferred_format: Literal["phone", "video", "messaging"]
    price_band: Literal["free_only", "under_25", "25_49", "50_99", "100_plus", "unsure"]
    wants_contact: bool = False
    contact_email: str | None = Field(default=None, max_length=254)

    @field_validator("contact_email")
    @classmethod
    def normalize_contact_email(cls, value: str | None) -> str | None:
        return _normalize_email(value) if value is not None else None

    @model_validator(mode="after")
    def validate_contact_choice(self):
        if self.wants_contact and not self.contact_email:
            raise ValueError("Enter an email address if you want to hear about a future pilot")
        if not self.wants_contact and self.contact_email:
            raise ValueError("An email address can only be submitted with contact consent")
        return self


class AdvocateApplicationRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    email: str = Field(..., min_length=3, max_length=254)
    region: str = Field(..., min_length=1, max_length=120)
    timezone: str = Field(..., min_length=1, max_length=64)
    years_experience: int = Field(..., ge=0, le=80)
    credentials: str = Field(default="", max_length=500)
    case_types: list[Literal["insurance_denial", "billing", "prior_authorization", "coverage", "other"]] = Field(
        ..., min_length=1, max_length=5
    )
    support_services: list[Literal["consultation", "document_review", "appeal_guidance", "ongoing_guidance"]] = Field(
        ..., min_length=1, max_length=4
    )
    formats: list[Literal["phone", "video", "messaging", "document_review"]] = Field(..., min_length=1, max_length=4)
    availability_days: list[Literal["weekday", "weekend"]] = Field(..., min_length=1, max_length=2)
    availability_times: list[Literal["morning", "afternoon", "evening"]] = Field(..., min_length=1, max_length=3)
    monthly_capacity: int = Field(..., ge=1, le=100)
    consultation_rate_usd: int | None = Field(default=None, ge=1, le=10000)
    document_review_rate_usd: int | None = Field(default=None, ge=1, le=10000)
    experience_summary: str = Field(default="", max_length=1000)
    contact_consent: bool

    @field_validator("name", "region", "timezone", "credentials", "experience_summary")
    @classmethod
    def strip_text(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized and value:
            raise ValueError("This field cannot contain only whitespace")
        return normalized

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return _normalize_email(value)

    @model_validator(mode="after")
    def require_contact_consent(self):
        if not self.contact_consent:
            raise ValueError("Consent to be contacted is required to submit an application")
        return self


class AdvocateApplicationStatusUpdate(BaseModel):
    status: Literal["new", "reviewing", "follow_up", "accepted", "closed"]
