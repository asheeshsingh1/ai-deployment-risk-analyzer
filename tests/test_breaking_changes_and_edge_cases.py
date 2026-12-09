import httpx
import pytest

from app.analyzer.change_signals import ChangeSignalDetector
from app.graph.nodes import (
    _apply_ai_review_to_assessment,
    _parse_sections,
    generate_analysis,
    prepare_context,
)
from app.graph.schemas import IntelligentPRReviewOutput, ReviewedBreakingChange
from app.risk.engine import RiskEngine
from app.risk.schemas import (
    ChangeRequestRiskAssessment,
    RiskAssessment,
    RiskFactor,
    RiskLevel,
)
from app.scm.exceptions import SCMRequestError
from app.scm.github.provider import GitHubProvider
from app.scm.schemas import ChangedFile
from app.scm.url_parser import ChangeRequestUrlError, ChangeRequestUrlParser


def test_detects_breaking_changes_across_diff_categories():
    files = [
        ChangedFile(
            filename="app/api/legacy.py",
            status="deleted",
            additions=0,
            deletions=40,
            changes=40,
            patch=None,
        ),
        ChangedFile(
            filename="app/api/users.py",
            status="modified",
            additions=2,
            deletions=2,
            changes=4,
            patch=(
                "-@router.get('/users')\n"
                "+@router.get('/v2/users')\n"
                "-def get_user(user_id: int):\n"
                "+def get_user(user_id: int, org_id: str):\n"
            ),
        ),
        ChangedFile(
            filename="migrations/002_drop_legacy.sql",
            status="added",
            additions=1,
            deletions=0,
            changes=1,
            patch="+ALTER TABLE users DROP COLUMN legacy_token;\n",
        ),
        ChangedFile(
            filename=".env.example",
            status="modified",
            additions=0,
            deletions=1,
            changes=1,
            patch="-API_SECRET=changeme\n",
        ),
    ]

    findings = ChangeSignalDetector.detect_breaking_changes(
        files,
        title="feat!: migrate users endpoint to v2",
        body="BREAKING CHANGE: removes v1 users endpoint",
    )
    categories = {f.category for f in findings}

    assert "declared_breaking_change" in categories
    assert "deleted_file" in categories
    assert "api_route_changed" in categories
    assert "signature_changed" in categories
    assert "destructive_database_change" in categories
    assert "breaking_config_or_port" in categories


def test_risk_engine_scores_breaking_change_detected():
    engine = RiskEngine(repository=None)
    from app.history.schemas import (
        DeploymentHistory,
        HistoricalIntelligence,
        IncidentHistory,
    )

    history = HistoricalIntelligence(
        service="users-api",
        window_days=30,
        deployments=DeploymentHistory(
            total_deployments=5,
            successful_deployments=5,
            failed_deployments=0,
            rolled_back_deployments=0,
            failure_rate=0.0,
            rollback_rate=0.0,
            recent_deployments=5,
        ),
        incidents=IncidentHistory(
            total_incidents=0,
            low_severity=0,
            medium_severity=0,
            high_severity=0,
            critical_severity=0,
            recent_incidents=0,
        ),
        evidence=[],
    )

    assessment = engine.assess(
        service_name="users-api",
        service_id=1,
        risk_signals=["breaking_change_detected", "api_change"],
        historical_intelligence=history,
    )
    assert assessment.score >= 30
    assert assessment.level in {RiskLevel.MEDIUM, RiskLevel.HIGH, RiskLevel.CRITICAL}


def test_prepare_context_includes_diffs_and_breaking_fallback(monkeypatch):
    patch = "-def create_order(item_id):\n+def create_order(item_id, tenant_id):\n"
    findings = ChangeSignalDetector.detect_breaking_changes(
        [
            ChangedFile(
                filename="app/api/orders.py",
                status="modified",
                additions=1,
                deletions=1,
                changes=2,
                patch=patch,
            )
        ],
        title="Update create_order",
    )

    assessment = ChangeRequestRiskAssessment(
        repository="owner/repo",
        change_request_number=7,
        change_request_title="Update create_order",
        affected_services=[],
        change_types=["api"],
        risk_signals=["api_change", "breaking_change_detected"],
        breaking_changes=findings,
        files_changed=1,
        lines_added=1,
        lines_deleted=1,
        changed_files=[
            ChangedFile(
                filename="app/api/orders.py",
                status="modified",
                additions=1,
                deletions=1,
                changes=2,
                patch=patch,
            )
        ],
        service_assessments=[],
        overall_score=30,
        overall_level=RiskLevel.MEDIUM,
        recommendation="Perform additional validation.",
        ai_explanation="",
        ai_recommendation="",
    )

    state = prepare_context(
        {
            "risk_assessment": assessment,
            "change_request_body": "Adds tenant_id",
        }
    )
    assert "Deterministic Breaking-Change Flags:" in state["context"]
    assert "signature_changed" in state["context"]
    assert "-def create_order(item_id):" in state["context"]

    # Force AI unavailable fallback and verify breaking changes are still flagged
    from app.config import Settings

    monkeypatch.setattr(
        "app.graph.nodes.get_settings",
        lambda: Settings(database_url="sqlite://", gemini_api_key=""),
    )
    result = generate_analysis(state)
    assert "BREAKING CHANGES FLAGGED" in result["explanation"]
    assert "create_order" in result["explanation"]


def test_url_parser_supports_pr_and_mr_subtabs():
    pr = ChangeRequestUrlParser.parse("https://github.com/owner/repo/pull/4/files")
    assert pr.provider == "github"
    assert pr.change_number == 4

    mr = ChangeRequestUrlParser.parse(
        "https://gitlab.com/org/proj/-/merge_requests/12/diffs"
    )
    assert mr.provider == "gitlab"
    assert mr.change_number == 12

    with pytest.raises(ChangeRequestUrlError):
        ChangeRequestUrlParser.parse("https://github.com/owner/repo/pull/4/unknown")


def test_github_provider_handles_non_json_payload(monkeypatch):
    provider = GitHubProvider(token="test")
    req = httpx.Request("GET", "https://api.github.com")
    monkeypatch.setattr(
        httpx,
        "request",
        lambda *args, **kwargs: httpx.Response(
            200, text="<html>bad gateway</html>", request=req
        ),
    )

    with pytest.raises(SCMRequestError, match="invalid JSON"):
        provider.get_change_request("owner", "repo", 1)


def test_entrypoint_import_signal_and_ai_semantic_review_elevate_score():
    files = [
        ChangedFile(
            filename="app/main.py",
            status="modified",
            additions=1,
            deletions=1,
            changes=2,
            patch="-from fastapi import FastAPI\n+from fastapi import FastAPIs\n",
        )
    ]
    _, signals = ChangeSignalDetector.detect(files)
    assert "entrypoint_or_import_change" in signals

    assessment = ChangeRequestRiskAssessment(
        repository="asheeshsingh1/ai-codebase-assistant",
        change_request_number=1,
        change_request_title="Fix import typo for FastAPI in main.py",
        affected_services=["app-service"],
        change_types=[],
        risk_signals=signals,
        breaking_changes=[],
        files_changed=1,
        lines_added=1,
        lines_deleted=1,
        changed_files=files,
        service_assessments=[
            RiskAssessment(
                service="app-service",
                score=20,
                level=RiskLevel.LOW,
                factors=[
                    RiskFactor(
                        name="entrypoint_or_import_change",
                        description="Entrypoint modified",
                        score=10,
                    )
                ],
                recommendation="Proceed with standard deployment.",
            )
        ],
        overall_score=20,
        overall_level=RiskLevel.LOW,
        recommendation="Proceed with standard deployment.",
        ai_explanation="",
        ai_recommendation="",
    )

    review = IntelligentPRReviewOutput(
        ai_risk_score=90,
        risk_adjustment_reason=(
            "Diff introduces invalid import FastAPIs despite claiming a typo fix."
        ),
        detected_breaking_changes=[
            ReviewedBreakingChange(
                category="breaking_import_change",
                file_path="app/main.py",
                severity="critical",
                summary="Changes valid FastAPI import to non-existent FastAPIs.",
                evidence=(
                    "-from fastapi import FastAPI -> +from fastapi import FastAPIs"
                ),
            )
        ],
        explanation="Fatal startup ImportError introduced in app/main.py.",
        recommendation="1. Reject PR #1 and restore FastAPI import.",
    )

    updated = _apply_ai_review_to_assessment(assessment, review)
    assert updated.overall_score == 90
    assert updated.overall_level == RiskLevel.CRITICAL
    assert "breaking_change_detected" in updated.risk_signals
    assert len(updated.breaking_changes) == 1
    assert updated.breaking_changes[0].severity == "critical"
    assert updated.service_assessments[0].score == 90
    assert "Block the deployment" in updated.recommendation

    expl, rec = _parse_sections(
        "EXPLANATION:\nDiff breaks startup.\n\nRECOMMENDATION:\n1. Fix import."
    )
    assert expl == "Diff breaks startup."
    assert rec == "1. Fix import."
