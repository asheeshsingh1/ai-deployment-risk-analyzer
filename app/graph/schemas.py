from typing import TypedDict

from app.risk.schemas import ChangeRequestRiskAssessment


class RiskGraphState(TypedDict, total=False):
    risk_assessment: ChangeRequestRiskAssessment
    change_request_body: str
    context: str
    explanation: str
    recommendation: str
