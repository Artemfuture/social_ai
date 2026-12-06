from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    HttpUrl,
    StringConstraints,
    field_validator,
    model_validator,
)

from app import examples

TextValue = Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^[^\x00]*$")]
NonEmpty = Annotated[TextValue, StringConstraints(min_length=1)]
Number = Annotated[Decimal, Field(max_digits=18, decimal_places=4, allow_inf_nan=False)]
IndicatorType = Literal["количественный", "качественный"]


class InputModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ProjectInput(InputModel):
    model_config = ConfigDict(json_schema_extra={"examples": [examples.PROJECT]})
    name: TextValue = Field(max_length=200)
    fpg_grant_id: Annotated[str, StringConstraints(pattern=r"^ФПГ-[0-9]{4}-[0-9]+$", max_length=64)]
    start_date: date
    end_date: date
    org_size: int = Field(ge=1, le=50)
    description: TextValue = Field(default="", max_length=100000)

    @model_validator(mode="after")
    def valid_dates(self):
        if self.end_date < self.start_date:
            raise ValueError("end_date must not precede start_date")
        return self


class ProjectResponse(ProjectInput):
    model_config = ConfigDict(
        from_attributes=True, json_schema_extra={"examples": [examples.PROJECT_RESPONSE]}
    )
    id: str
    status: Literal["active"]


class ParticipantInput(InputModel):
    model_config = ConfigDict(json_schema_extra={"examples": [examples.EVENT["participants"][0]]})
    pseudonym: Annotated[str, StringConstraints(pattern=r"^P-[0-9a-fA-F]{8}$")]
    category: Annotated[NonEmpty, Field(max_length=100)]

    @field_validator("pseudonym")
    @classmethod
    def canonical_pseudonym(cls, value: str) -> str:
        return value.upper()


class AttachmentInput(InputModel):
    model_config = ConfigDict(json_schema_extra={"examples": [examples.EVENT["attachments"][0]]})
    file_name: Annotated[NonEmpty, Field(max_length=255)]
    material_type: Annotated[NonEmpty, Field(max_length=100)]
    url: HttpUrl = Field(max_length=4096)


class EventInput(InputModel):
    model_config = ConfigDict(json_schema_extra={"examples": [examples.EVENT]})
    title: Annotated[NonEmpty, Field(max_length=200)]
    date: date
    location: TextValue = Field(max_length=300)
    description: TextValue = Field(default="", max_length=100000)
    participants: list[ParticipantInput] = Field(default_factory=list, max_length=10000)
    attachments: list[AttachmentInput] = Field(default_factory=list, max_length=1000)

    @model_validator(mode="after")
    def unique_participants(self):
        names = [p.pseudonym for p in self.participants]
        if len(set(names)) != len(names):
            raise ValueError("A pseudonym may occur only once in an event")
        return self


class EventResponse(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={"examples": [{"id": "evt_demo", "participant_count": 1}]}
    )
    id: str
    participant_count: int


class IndicatorInput(InputModel):
    model_config = ConfigDict(json_schema_extra={"examples": [examples.INDICATOR]})
    name: TextValue = Field(max_length=200)
    indicator_type: IndicatorType
    value: Number
    target_value: Annotated[Number, Field(ge=0)] | None = None
    unit: TextValue = Field(max_length=100)
    period: Annotated[NonEmpty, Field(max_length=100)]
    event_id: Annotated[NonEmpty, Field(max_length=64)]

    @model_validator(mode="after")
    def qualitative_range(self):
        if self.indicator_type == "качественный" and not Decimal(1) <= self.value <= Decimal(5):
            raise ValueError("Qualitative value must be between 1 and 5")
        return self


class IndicatorResponse(BaseModel):
    model_config = ConfigDict(
        from_attributes=True, json_schema_extra={"examples": [examples.INDICATOR_RESPONSE]}
    )
    id: str
    name: str
    indicator_type: IndicatorType
    value: float
    target_value: float | None
    unit: str
    period: str
    event_id: str
    deviation_pct: float | None
    warning: str | None


class ReportInput(InputModel):
    model_config = ConfigDict(json_schema_extra={"examples": [examples.REPORT]})
    project_id: Annotated[NonEmpty, Field(max_length=64)]
    period_start: date
    period_end: date

    @model_validator(mode="after")
    def valid_period(self):
        if self.period_end < self.period_start:
            raise ValueError("period_end must not precede period_start")
        return self


class Summary(BaseModel):
    model_config = ConfigDict(json_schema_extra={"examples": [examples.SUMMARY]})
    indicators_total: int
    indicators_with_target: int
    warnings: list[str]


class ReportResponse(BaseModel):
    model_config = ConfigDict(
        from_attributes=True, json_schema_extra={"examples": [examples.REPORT_RESPONSE]}
    )
    id: str
    project_id: str
    period_start: date
    period_end: date
    status: Literal["черновик", "утверждён"]
    summary: Summary
    completeness_pct: int


class HistoryResponse(BaseModel):
    model_config = ConfigDict(
        from_attributes=True,
        json_schema_extra={
            "examples": [
                {
                    "id": "history_example",
                    "field_name": "org_size",
                    "old_value": 5,
                    "new_value": 8,
                    "timestamp": "2026-02-16T12:00:00Z",
                }
            ]
        },
    )
    id: str
    field_name: str
    old_value: str | int | None
    new_value: str | int | None
    timestamp: datetime


class HealthResponse(BaseModel):
    model_config = ConfigDict(json_schema_extra={"examples": [{"status": "ok"}]})
    status: Literal["ok"]
