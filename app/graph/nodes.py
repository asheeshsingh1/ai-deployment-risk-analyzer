import logging
import re
import ssl
import time

import httpx
from langchain_core.prompts import ChatPromptTemplate
from langchain_google_genai import ChatGoogleGenerativeAI

from app.analyzer.schemas import BreakingChange
from app.config import get_settings
from app.graph.schemas import IntelligentPRReviewOutput, RiskGraphState
from app.risk.engine import RiskEngine
from app.risk.schemas import ChangeRequestRiskAssessment, RiskFactor


logger = logging.getLogger(__name__)


AI_UNAVAILABLE_EXPLANATION = (
    "AI analysis is currently unavailable because the Gemini service "
    "has reached its usage limit or could not be reached. "
    "The risk assessment is based entirely on the deterministic "
    "risk engine."
)

AI_UNAVAILABLE_RECOMMENDATION = (
    "AI recommendations are currently unavailable. "
    "Use the deterministic risk factors and historical deployment "
    "evidence to make the deployment decision."
)

_MAX_PATCH_PER_FILE = 1800
_MAX_TOTAL_PATCH_CHARS = 12000


def _build_diff_context(assessment: ChangeRequestRiskAssessment) -> str:
    breaking_files = {bc.file_path for bc in assessment.breaking_changes}
    ordered_files = sorted(
        assessment.changed_files,
        key=lambda f: (0 if f.filename in breaking_files else 1, -f.changes),
    )

    sections: list[str] = []
    used_chars = 0

    for file in ordered_files:
        header = (
            f"- {file.filename} ({file.status}, "
            f"+{file.additions}/-{file.deletions})"
        )
        patch = (file.patch or "").strip()
        if not patch or used_chars >= _MAX_TOTAL_PATCH_CHARS:
            sections.append(header)
            continue

        remaining = _MAX_TOTAL_PATCH_CHARS - used_chars
        budget = min(_MAX_PATCH_PER_FILE, remaining)
        if len(patch) > budget:
            patch_snippet = patch[:budget].rstrip() + "\n... [diff truncated]"
        else:
            patch_snippet = patch

        used_chars += len(patch_snippet)
        sections.append(f"{header}\n```diff\n{patch_snippet}\n```")

    return "\n\n".join(sections) or "Changed file details unavailable."


def _classify_ai_error(exc: Exception) -> str:
    msg = str(exc).lower()
    if "not configured" in msg:
        return "Gemini API key is not configured"
    if any(
        k in msg
        for k in (
            "401",
            "403",
            "unauthenticated",
            "api key not valid",
            "access_token_type_unsupported",
        )
    ):
        return "Gemini API key authentication failed"
    if any(k in msg for k in ("429", "quota", "resource_exhausted", "rate limit")):
        return "Gemini usage limit or rate limit exceeded"
    if any(k in msg for k in ("404", "not_found", "model")):
        return "configured Gemini model was unavailable"
    return "Gemini service could not be reached"


def _build_deterministic_fallback(
    assessment: ChangeRequestRiskAssessment,
    reason: str,
) -> tuple[str, str]:
    parts: list[str] = [
        f"AI review is unavailable ({reason}). "
        "The assessment below reflects deterministic code and history analysis."
    ]

    if assessment.breaking_changes:
        lines = [f"BREAKING CHANGES FLAGGED ({len(assessment.breaking_changes)}):"]
        for bc in assessment.breaking_changes[:6]:
            lines.append(
                f"- [{bc.severity.upper()}] {bc.file_path}: "
                f"{bc.summary} ({bc.evidence})"
            )
        parts.append("\n".join(lines))
    else:
        parts.append(
            "No deterministic breaking changes were detected in the inspected diffs."
        )

    if assessment.breaking_changes:
        rec = (
            "1. Review and resolve or version the flagged breaking changes "
            "before merging.\n"
            "2. Coordinate consumer/schema migrations and add backward-compatible "
            "fallbacks where needed.\n"
            f"3. {assessment.recommendation}"
        )
    else:
        rec = (
            f"1. {assessment.recommendation}\n"
            "2. Review the deterministic risk factors and changed diffs "
            "prior to rollout."
        )

    return "\n\n".join(parts), rec


def prepare_context(state: RiskGraphState) -> RiskGraphState:
    assessment = state["risk_assessment"]
    body = (state.get("change_request_body") or "").strip()

    factors = "\n".join(
        f"- {factor.name}: {factor.description} (score: {factor.score})"
        for service_assessment in assessment.service_assessments
        for factor in service_assessment.factors
    )

    breaking_section = (
        "\n".join(
            f"- [{bc.severity.upper()}] {bc.category} in {bc.file_path}: "
            f"{bc.summary} | Evidence: {bc.evidence}"
            for bc in assessment.breaking_changes
        )
        or "- None deterministically detected (still inspect diffs below carefully)"
    )

    historical_sections = []
    for service_assessment in assessment.service_assessments:
        historical = service_assessment.historical_intelligence
        if historical is None:
            continue

        deployment_history = historical.deployments
        incident_history = historical.incidents

        historical_sections.append(
            f"""
Service: {historical.service}

Historical window:
- {historical.window_days} days

Deployments:
- Total: {deployment_history.total_deployments}
- Successful: {deployment_history.successful_deployments}
- Failed: {deployment_history.failed_deployments}
- Rolled back: {deployment_history.rolled_back_deployments}
- Failure/rollback rate: {deployment_history.failure_rate:.0%}
- Rollback rate: {deployment_history.rollback_rate:.0%}
- Deployments in last 30 days: {deployment_history.recent_deployments}

Incidents:
- Total: {incident_history.total_incidents}
- Low: {incident_history.low_severity}
- Medium: {incident_history.medium_severity}
- High: {incident_history.high_severity}
- Critical: {incident_history.critical_severity}
- Incidents in last 30 days: {incident_history.recent_incidents}

Historical evidence:
{chr(10).join(f"- {item}" for item in historical.evidence) or "- None"}
""".strip()
        )

    historical_context = (
        "\n\n".join(historical_sections) or "Historical intelligence unavailable."
    )

    diff_context = _build_diff_context(assessment)

    pr_description = body[:1200] if body else "No PR description provided."

    affected_services_text = (
        "\n".join(f"- {service}" for service in assessment.affected_services)
        or "- None identified"
    )
    change_types_text = (
        "\n".join(f"- {ct}" for ct in assessment.change_types) or "- None identified"
    )
    risk_signals_text = (
        "\n".join(f"- {signal}" for signal in assessment.risk_signals)
        or "- None identified"
    )

    context = f"""
Repository: {assessment.repository}

Change Request:
- Number: {assessment.change_request_number}
- Title: {assessment.change_request_title}
- Description: {pr_description}

Affected services:
{affected_services_text}

Change types:
{change_types_text}

Risk signals:
{risk_signals_text}

Deterministic Breaking-Change Flags:
{breaking_section}

Files changed: {assessment.files_changed}
Lines added: {assessment.lines_added}
Lines deleted: {assessment.lines_deleted}

Deterministic risk score: {assessment.overall_score}/100
Deterministic risk level: {assessment.overall_level.value}

Risk factors:
{factors or "- No risk factors."}

Historical Intelligence:
{historical_context}

Changed files and code diffs:
{diff_context}
""".strip()

    return {
        **state,
        "context": context,
    }


def _parse_sections(content: str) -> tuple[str, str]:
    match = re.search(
        r"(?:^|\n)\s*(?:#{1,3}\s*|\*\*)?RECOMMENDATION\b\s*(?:\*\*)?:?\s*",
        content,
        re.IGNORECASE,
    )
    if match:
        explanation = content[: match.start()]
        recommendation = content[match.end() :]
    else:
        explanation = content
        recommendation = ""

    explanation = re.sub(
        r"^\s*(?:#{1,3}\s*|\*\*)?EXPLANATION\b\s*(?:\*\*)?:?\s*",
        "",
        explanation,
        count=1,
        flags=re.IGNORECASE,
    ).strip()
    return explanation, recommendation.strip()


def _extract_response_text(response: object) -> str:
    text_attr = getattr(response, "text", None)
    if isinstance(text_attr, str) and text_attr.strip():
        return text_attr
    content = getattr(response, "content", "")
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = [
            item["text"]
            for item in content
            if isinstance(item, dict) and isinstance(item.get("text"), str)
        ]
        if parts:
            return "".join(parts)
    return str(content)


def _is_transient_transport_error(exc: Exception) -> bool:
    msg = str(exc).lower()
    if any(t in msg for t in ("401", "403", "404", "429", "api key not valid")):
        return False
    if isinstance(
        exc, (ssl.SSLError, ConnectionError, TimeoutError, httpx.TransportError)
    ):
        return True
    return any(
        token in msg
        for token in (
            "bad record mac",
            "sslv3_alert_bad_record_mac",
            "unexpected eof",
            "connection reset",
            "broken pipe",
            "timed out",
        )
    )


def _invoke_with_retry(fn, attempts: int = 3):
    for attempt in range(attempts):
        try:
            return fn()
        except Exception as exc:
            if attempt >= attempts - 1 or not _is_transient_transport_error(exc):
                raise
            time.sleep(0.5 * (2**attempt))


def _apply_ai_review_to_assessment(
    assessment: ChangeRequestRiskAssessment,
    review: IntelligentPRReviewOutput,
) -> ChangeRequestRiskAssessment:
    merged_breaking = list(assessment.breaking_changes)
    seen = {(bc.category, bc.file_path, bc.summary) for bc in merged_breaking}

    for item in review.detected_breaking_changes:
        key = (item.category, item.file_path, item.summary)
        if key in seen:
            continue
        seen.add(key)
        merged_breaking.append(
            BreakingChange(
                category=item.category,
                file_path=item.file_path,
                severity=item.severity,
                summary=item.summary,
                evidence=item.evidence[:240],
            )
        )

    severity_floor = 0
    for bc in merged_breaking:
        sev = bc.severity.lower()
        if sev == "critical":
            severity_floor = max(severity_floor, 75)
        elif sev == "high":
            severity_floor = max(severity_floor, 50)
        elif sev == "medium":
            severity_floor = max(severity_floor, 25)

    final_score = max(
        assessment.overall_score,
        min(100, review.ai_risk_score),
        severity_floor,
    )
    final_level = RiskEngine._risk_level(final_score)
    final_recommendation = RiskEngine._recommendation(final_level)

    risk_signals = list(assessment.risk_signals)
    if merged_breaking and "breaking_change_detected" not in risk_signals:
        risk_signals.append("breaking_change_detected")
        risk_signals.sort()

    updated_services = list(assessment.service_assessments)
    if final_score > assessment.overall_score or review.detected_breaking_changes:
        reason = review.risk_adjustment_reason.strip() or (
            "AI PR diff review identified elevated deployment or breaking-change risk."
        )
        updated_services = []
        for sa in assessment.service_assessments:
            delta = max(0, final_score - sa.score)
            new_factors = list(sa.factors)
            if delta > 0 or review.detected_breaking_changes:
                new_factors.append(
                    RiskFactor(
                        name="ai_semantic_pr_review",
                        description=reason,
                        score=delta,
                    )
                )
            new_score = min(100, max(sa.score, final_score))
            new_level = RiskEngine._risk_level(new_score)
            updated_services.append(
                sa.model_copy(
                    update={
                        "score": new_score,
                        "level": new_level,
                        "factors": new_factors,
                        "recommendation": RiskEngine._recommendation(new_level),
                    }
                )
            )

    return assessment.model_copy(
        update={
            "breaking_changes": merged_breaking,
            "risk_signals": risk_signals,
            "service_assessments": updated_services,
            "overall_score": final_score,
            "overall_level": final_level,
            "recommendation": final_recommendation,
        }
    )


def generate_analysis(state: RiskGraphState) -> RiskGraphState:
    settings = get_settings()
    assessment = state["risk_assessment"]

    try:
        llm = ChatGoogleGenerativeAI(
            model=settings.gemini_model,
            google_api_key=settings.require_gemini_api_key(),
            temperature=0,
        )

        prompt = ChatPromptTemplate.from_messages(
            [
                (
                    "system",
                    """
You are a senior site reliability and code-review engineer performing an
intelligent PR review and semantic deployment risk assessment.

An initial deterministic baseline score and signal list are provided, but you MUST
inspect the actual code diffs line-by-line against the PR title, description,
language runtime semantics, and deployment history.

CRITICAL CHECKS:
1. TITLE vs DIFF CONTRADICTION & TYPO/SYMBOL BUGS:
   Compare the PR title/description with the actual `-` and `+` diff lines.
   Flag cases where the PR claims a fix/refactor (e.g. "Fix typo") but actually
   introduces a typo, non-existent import/symbol (like `FastAPIs` instead of `FastAPI`),
   inverted boolean logic, syntax error, or runtime/startup crash.
2. BREAKING CHANGES FIRST:
   Explicitly flag any breaking changes found in the diffs or deterministic flags
   (broken/non-existent imports causing ImportError, removed/renamed public symbols
   or routes, altered function signatures, deleted source/config files, destructive
   DB migrations, changed API status codes/schemas, or removed env vars/ports).
   State exact filenames, symbols, and diff evidence.
3. SEMANTIC RISK SCORING (`ai_risk_score` 0-100):
   - 80-100 (CRITICAL): Startup/runtime crashes, ImportError/SyntaxError, critical
     breaking changes, destructive SQL without guard, broken auth/security checks.
   - 50-79 (HIGH): Non-backward-compatible API/schema/config changes or risky bugs.
   - 25-49 (MEDIUM): Moderate behavioral/infra/dependency changes needing verification.
   - 0-24 (LOW): ONLY when the diff is verified safe, accurate, and non-breaking.
   Never leave the score low just because only 1 file or 2 lines changed if that
   change breaks startup or introduces a breaking bug.

Use ONLY facts present in the supplied context and diffs.
Do not invent incidents, metrics, services, or code changes.
""",
                ),
                ("human", "{context}"),
            ]
        )

        try:
            structured_llm = llm.with_structured_output(IntelligentPRReviewOutput)
            review = _invoke_with_retry(
                lambda: (prompt | structured_llm).invoke({"context": state["context"]})
            )
            if isinstance(review, IntelligentPRReviewOutput):
                updated_assessment = _apply_ai_review_to_assessment(assessment, review)
                return {
                    **state,
                    "risk_assessment": updated_assessment,
                    "explanation": review.explanation.strip(),
                    "recommendation": (
                        review.recommendation.strip()
                        or updated_assessment.recommendation
                    ),
                }
        except Exception as structured_exc:
            if _is_transient_transport_error(structured_exc):
                raise
            logger.debug(
                "Structured review fallback to text mode: %s",
                structured_exc,
            )

        chain = prompt | llm
        response = _invoke_with_retry(
            lambda: chain.invoke({"context": state["context"]})
        )
        content = _extract_response_text(response)
        explanation, recommendation = _parse_sections(content)

        return {
            **state,
            "risk_assessment": assessment,
            "explanation": explanation or content.strip(),
            "recommendation": recommendation or assessment.recommendation,
        }

    except Exception as exc:
        logger.warning(
            "AI analysis unavailable. Continuing with deterministic risk assessment.",
            exc_info=True,
        )
        reason = _classify_ai_error(exc)
        explanation, recommendation = _build_deterministic_fallback(assessment, reason)

        return {
            **state,
            "explanation": explanation,
            "recommendation": recommendation,
        }
