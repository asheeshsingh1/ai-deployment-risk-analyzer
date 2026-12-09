from typing import Literal, TypedDict

from pydantic import BaseModel, Field

from app.risk.schemas import ChangeRequestRiskAssessment


class ReviewedBreakingChange(BaseModel):
    category: str = Field(
        description=(
            "Short snake_case category, e.g. breaking_import_change, "
            "title_diff_mismatch, runtime_crash, api_contract_change, "
            "symbol_removed, destructive_database_change."
        )
    )
    file_path: str = Field(description="Affected file path from the diff.")
    severity: Literal["critical", "high", "medium"] = Field(
        description="Severity of the breaking change."
    )
    summary: str = Field(description="Concise explanation of why the change breaks.")
    evidence: str = Field(description="Exact diff lines or symbol causing breakage.")


class IntelligentPRReviewOutput(BaseModel):
    ai_risk_score: int = Field(
        ge=0,
        le=100,
        description=(
            "Overall semantic deployment risk score (0-100) reflecting actual diff "
            "correctness, startup/runtime breakage, breaking changes, title/diff "
            "mismatches, and deployment history."
        ),
    )
    risk_adjustment_reason: str = Field(
        description="One-sentence justification for the semantic risk score."
    )
    detected_breaking_changes: list[ReviewedBreakingChange] = Field(
        default_factory=list,
        description="Concrete breaking changes or startup/runtime bugs found in diffs.",
    )
    explanation: str = Field(
        description=(
            "2-4 concise paragraphs reviewing the diff, calling out breaking changes "
            "or title/diff mismatches first, then historical context."
        )
    )
    recommendation: str = Field(
        description="Numbered list of actionable review and deployment steps."
    )


class RiskGraphState(TypedDict, total=False):
    risk_assessment: ChangeRequestRiskAssessment
    change_request_body: str
    context: str
    explanation: str
    recommendation: str
