from __future__ import annotations

import re

from app.analyzer.schemas import BreakingChange
from app.scm.schemas import ChangedFile


class ChangeSignalDetector:
    """
    Deterministically detects risk-relevant characteristics and breaking changes
    from changed files, patches, and PR metadata.
    """

    API_KEYWORDS = (
        "api",
        "route",
        "routes",
        "controller",
        "handler",
        "endpoint",
        "router",
        "schema",
    )

    DATABASE_KEYWORDS = (
        "migration",
        "migrations",
        "schema",
        "models",
        "repository",
        "repositories",
    )

    AUTH_KEYWORDS = (
        "auth",
        "authentication",
        "authorization",
        "permission",
        "permissions",
        "rbac",
        "jwt",
        "oauth",
        "session",
    )

    DEPENDENCY_FILES = (
        "package.json",
        "package-lock.json",
        "yarn.lock",
        "pnpm-lock.yaml",
        "requirements.txt",
        "requirements-dev.txt",
        "poetry.lock",
        "pyproject.toml",
        "pipfile",
        "pipfile.lock",
        "go.mod",
        "go.sum",
        "cargo.toml",
        "cargo.lock",
    )

    CONFIG_EXTENSIONS = (
        ".env",
        ".ini",
        ".conf",
        ".cfg",
        ".properties",
        ".toml",
        ".json",
        ".yaml",
        ".yml",
    )

    INFRASTRUCTURE_EXTENSIONS = (
        ".dockerfile",
        ".yaml",
        ".yml",
        ".tf",
        ".tfvars",
    )

    ENTRYPOINT_BASENAMES = frozenset(
        {
            "main.py",
            "app.py",
            "server.py",
            "wsgi.py",
            "asgi.py",
            "index.ts",
            "index.js",
            "server.ts",
            "server.js",
            "app.ts",
            "app.js",
            "main.go",
            "main.rs",
        }
    )

    _IMPORT_CHANGE_RE = re.compile(
        r"^[+-](?!\+\+|--)\s*(?:from\s+\S+\s+import\s+\S+|import\s+\S+)",
        re.MULTILINE,
    )

    _REMOVED_ROUTE_RE = re.compile(
        r"^-(?!-)\s*(?:@(?:app|router|bp)\.(?:get|post|put|patch|delete|route)\(|"
        r"(?:app|router|r)\.(?:get|post|put|patch|delete)\(|"
        r"@(?:Get|Post|Put|Patch|Delete|Request)Mapping\b)",
        re.IGNORECASE | re.MULTILINE,
    )

    _REMOVED_SYMBOL_RE = re.compile(
        r"^-(?!-)\s*(?:export\s+)?(?:default\s+)?(?:async\s+)?"
        r"(?:def|class|function\*?|func|pub\s+fn|pub\s+struct|interface|type)\s+"
        r"([A-Za-z_][A-Za-z0-9_]*)\s*(\([^)]*\))?",
        re.MULTILINE,
    )

    _ADDED_SYMBOL_RE = re.compile(
        r"^\+(?!\+)\s*(?:export\s+)?(?:default\s+)?(?:async\s+)?"
        r"(?:def|class|function\*?|func|pub\s+fn|pub\s+struct|interface|type)\s+"
        r"([A-Za-z_][A-Za-z0-9_]*)\s*(\([^)]*\))?",
        re.MULTILINE,
    )

    _DESTRUCTIVE_SQL_RE = re.compile(
        r"^\+(?!\+)\s*.*\b(?:DROP\s+(?:TABLE|COLUMN|INDEX|VIEW)|"
        r"ALTER\s+TABLE\s+\S+\s+(?:DROP|RENAME|ALTER\s+COLUMN)|"
        r"TRUNCATE\s+TABLE)\b",
        re.IGNORECASE | re.MULTILINE,
    )

    _REMOVED_ENV_OR_PORT_RE = re.compile(
        r"^-(?!-)\s*(?:([A-Z][A-Z0-9_]{2,})\s*=|"
        r"EXPOSE\s+\d+|[\"']?port[\"']?\s*[:=]\s*\d+)",
        re.MULTILINE,
    )

    _BREAKING_TITLE_RE = re.compile(
        r"(?:\bBREAKING[\s_-]+CHANGE\b|^[a-z]+(?:\([^)]+\))?!:)",
        re.IGNORECASE | re.MULTILINE,
    )

    @staticmethod
    def _filename(file: ChangedFile) -> str:
        return file.filename.strip().lower()

    @staticmethod
    def _patch(file: ChangedFile) -> str:
        return file.patch or ""

    @classmethod
    def _contains_keyword(
        cls,
        filename: str,
        keywords: tuple[str, ...],
    ) -> bool:
        return any(keyword in filename for keyword in keywords)

    @classmethod
    def _is_dockerfile(cls, filename: str) -> bool:
        basename = filename.rsplit("/", 1)[-1]
        return basename == "dockerfile" or basename.startswith("dockerfile.")

    @classmethod
    def _is_dependency_file(cls, filename: str) -> bool:
        basename = filename.rsplit("/", 1)[-1]
        return basename in cls.DEPENDENCY_FILES

    @classmethod
    def _is_configuration_file(cls, filename: str) -> bool:
        basename = filename.rsplit("/", 1)[-1]
        return basename.startswith(".env") or basename.endswith(cls.CONFIG_EXTENSIONS)

    @classmethod
    def _is_infrastructure_file(cls, filename: str) -> bool:
        return (
            cls._is_dockerfile(filename)
            or filename.endswith(cls.INFRASTRUCTURE_EXTENSIONS)
            or "/k8s/" in f"/{filename}/"
            or "/kubernetes/" in f"/{filename}/"
            or "/helm/" in f"/{filename}/"
            or "/terraform/" in f"/{filename}/"
        )

    @classmethod
    def _has_auth_change(cls, filename: str, patch: str) -> bool:
        return cls._contains_keyword(filename, cls.AUTH_KEYWORDS) or any(
            keyword in patch.lower() for keyword in cls.AUTH_KEYWORDS
        )

    @staticmethod
    def _has_breaking_api_change(patch: str) -> bool:
        patch_lower = patch.lower()
        breaking_patterns = (
            "status(",
            "status_code",
            "status code",
            "delete(",
            "removed",
            "breaking",
            "required",
            "response_model",
            "request_model",
        )
        return any(pattern in patch_lower for pattern in breaking_patterns)

    @staticmethod
    def _is_large_change(file: ChangedFile) -> bool:
        return file.changes >= 100

    @classmethod
    def _is_entrypoint_file(cls, filename: str) -> bool:
        basename = filename.rsplit("/", 1)[-1]
        return basename in cls.ENTRYPOINT_BASENAMES

    @classmethod
    def _has_import_change(cls, patch: str) -> bool:
        return bool(patch and cls._IMPORT_CHANGE_RE.search(patch))

    @classmethod
    def detect_breaking_changes(
        cls,
        files: list[ChangedFile],
        *,
        title: str = "",
        body: str | None = None,
    ) -> list[BreakingChange]:
        findings: list[BreakingChange] = []
        seen: set[tuple[str, str, str]] = set()

        def add_finding(
            *,
            category: str,
            file_path: str,
            severity: str,
            summary: str,
            evidence: str,
        ) -> None:
            key = (category, file_path, summary)
            if key in seen:
                return
            seen.add(key)
            findings.append(
                BreakingChange(
                    category=category,
                    file_path=file_path,
                    severity=severity,
                    summary=summary,
                    evidence=evidence[:240],
                )
            )

        pr_text = "\n".join(part for part in (title, body or "") if part)
        if pr_text and cls._BREAKING_TITLE_RE.search(pr_text):
            add_finding(
                category="declared_breaking_change",
                file_path="pull_request",
                severity="critical",
                summary="PR title or description explicitly marks a breaking change.",
                evidence=title.strip(),
            )

        for file in files:
            filename = cls._filename(file)
            patch = cls._patch(file)
            is_doc_or_test = (
                filename.endswith((".md", ".txt", ".rst"))
                or "/tests/" in f"/{filename}/"
                or filename.startswith("tests/")
                or "/test_" in f"/{filename}"
            )

            # 1. Deleted code/API/schema/config files
            if file.status == "deleted" and not is_doc_or_test:
                add_finding(
                    category="deleted_file",
                    file_path=file.filename,
                    severity="high",
                    summary=(
                        f"Deleted source or config file '{file.filename}' "
                        f"({file.deletions} lines removed)."
                    ),
                    evidence=f"File status: deleted (-{file.deletions} lines)",
                )

            if not patch or is_doc_or_test:
                continue

            # 2. Removed or modified API routes / endpoints
            route_match = cls._REMOVED_ROUTE_RE.search(patch)
            if route_match:
                add_finding(
                    category="api_route_changed",
                    file_path=file.filename,
                    severity="high",
                    summary=(
                        f"HTTP route/endpoint modified or removed in "
                        f"'{file.filename}'."
                    ),
                    evidence=route_match.group(0).lstrip("-").strip(),
                )

            # 3. API contract / status code / schema field changes in API files
            if cls._contains_keyword(
                filename, cls.API_KEYWORDS
            ) and cls._has_breaking_api_change(patch):
                evidence_line = next(
                    (
                        line.strip()
                        for line in patch.splitlines()
                        if line.startswith(("-", "+"))
                        and not line.startswith(("---", "+++"))
                        and any(
                            k in line.lower()
                            for k in (
                                "status",
                                "response_model",
                                "request_model",
                                "required",
                                "delete(",
                            )
                        )
                    ),
                    "API contract or status code modified",
                )
                add_finding(
                    category="api_contract_change",
                    file_path=file.filename,
                    severity="high",
                    summary=(
                        f"Potential API contract, status code, or schema "
                        f"change in '{file.filename}'."
                    ),
                    evidence=evidence_line,
                )

            # 4. Removed or signature-changed symbols (functions, classes, interfaces)
            added_symbols = {
                name: (sig or "").strip()
                for name, sig in cls._ADDED_SYMBOL_RE.findall(patch)
            }
            for name, removed_sig in cls._REMOVED_SYMBOL_RE.findall(patch):
                if name.startswith("_"):
                    continue
                cleaned_removed_sig = (removed_sig or "").strip()
                if name not in added_symbols:
                    add_finding(
                        category="symbol_removed",
                        file_path=file.filename,
                        severity="high",
                        summary=(
                            f"Public symbol '{name}' was removed or renamed "
                            f"in '{file.filename}'."
                        ),
                        evidence=f"-{name}{cleaned_removed_sig}",
                    )
                elif cleaned_removed_sig and added_symbols[name] != cleaned_removed_sig:
                    add_finding(
                        category="signature_changed",
                        file_path=file.filename,
                        severity="high",
                        summary=f"Signature of '{name}' changed in '{file.filename}'.",
                        evidence=(
                            f"-{name}{cleaned_removed_sig} -> "
                            f"+{name}{added_symbols[name]}"
                        ),
                    )

            # 5. Destructive SQL / migration operations
            sql_match = cls._DESTRUCTIVE_SQL_RE.search(patch)
            if sql_match:
                add_finding(
                    category="destructive_database_change",
                    file_path=file.filename,
                    severity="critical",
                    summary=f"Destructive SQL operation in '{file.filename}'.",
                    evidence=sql_match.group(0).lstrip("+").strip(),
                )

            # 6. Removed environment variables or ports in config/infra
            if cls._is_configuration_file(filename) or cls._is_infrastructure_file(
                filename
            ):
                env_match = cls._REMOVED_ENV_OR_PORT_RE.search(patch)
                if env_match:
                    add_finding(
                        category="breaking_config_or_port",
                        file_path=file.filename,
                        severity="medium",
                        summary=(
                            f"Env variable or port mapping changed in "
                            f"'{file.filename}'."
                        ),
                        evidence=env_match.group(0).lstrip("-").strip(),
                    )

        return findings

    @classmethod
    def detect(
        cls,
        files: list[ChangedFile],
    ) -> tuple[list[str], list[str]]:
        change_types: set[str] = set()
        risk_signals: set[str] = set()

        total_changes = sum(file.changes for file in files)

        for file in files:
            filename = cls._filename(file)
            patch = cls._patch(file)

            if cls._is_infrastructure_file(filename):
                change_types.add("infrastructure")
                risk_signals.add("infrastructure_change")

            if filename.endswith(".sql") or cls._contains_keyword(
                filename,
                cls.DATABASE_KEYWORDS,
            ):
                change_types.add("database")
                risk_signals.add("database_change")

            if cls._contains_keyword(
                filename,
                cls.API_KEYWORDS,
            ):
                change_types.add("api")
                risk_signals.add("api_change")

                if cls._has_breaking_api_change(patch):
                    risk_signals.add("potential_breaking_api_change")

            if cls._has_auth_change(filename, patch):
                change_types.add("security")
                risk_signals.add("authentication_or_authorization_change")

            if cls._is_dependency_file(filename):
                change_types.add("dependency")
                risk_signals.add("dependency_change")

            if cls._is_configuration_file(filename) and not cls._is_dependency_file(
                filename
            ):
                change_types.add("configuration")
                risk_signals.add("configuration_change")

            if cls._is_large_change(file):
                risk_signals.add("large_file_change")

            if cls._is_entrypoint_file(filename) or cls._has_import_change(patch):
                risk_signals.add("entrypoint_or_import_change")

        if total_changes >= 500:
            risk_signals.add("large_change")

        return (
            sorted(change_types),
            sorted(risk_signals),
        )
