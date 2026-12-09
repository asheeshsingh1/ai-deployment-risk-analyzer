from enum import Enum

from pydantic import BaseModel, Field

from app.analyzer.schemas import BreakingChange
from app.history.schemas import HistoricalIntelligence
from app.scm.schemas import ChangedFile


class RiskLevel(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class RiskFactor(BaseModel):
    name: str
    description: str
    score: int = Field(
        ge=0,
        le=100,
    )


class RiskAssessment(BaseModel):
    service: str

    score: int = Field(
        ge=0,
        le=100,
    )

    level: RiskLevel

    factors: list[RiskFactor]

    recommendation: str

    historical_intelligence: HistoricalIntelligence | None = None


class ChangeRequestRiskAssessment(BaseModel):
    repository: str

    change_request_number: int

    change_request_title: str

    affected_services: list[str]

    change_types: list[str]

    risk_signals: list[str]

    breaking_changes: list[BreakingChange] = Field(default_factory=list)

    files_changed: int

    lines_added: int

    lines_deleted: int

    changed_files: list[ChangedFile]

    service_assessments: list[RiskAssessment]

    overall_score: int = Field(
        ge=0,
        le=100,
    )

    overall_level: RiskLevel

    recommendation: str

    ai_explanation: str

    ai_recommendation: str
