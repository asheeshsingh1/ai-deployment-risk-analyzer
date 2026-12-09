import { useRef, useState } from "react";

import AIInsights from "./components/AIInsights";
import AnalysisForm from "./components/AnalysisForm";
import BreakingChanges from "./components/BreakingChanges";
import ChangedFiles from "./components/ChangedFiles";
import Header from "./components/Header";
import HistoricalIntelligence from "./components/HistoricalIntelligence";
import PageContainer from "./components/PageContainer";
import RiskFactors from "./components/RiskFactors";
import RiskSummary from "./components/RiskSummary";
import type { AnalysisResponse } from "./types/analysis";

const surfaceUrl =
    import.meta.env.VITE_SURFACE_URL ?? "http://localhost:3001";
const codebaseUrl =
    import.meta.env.VITE_CODEBASE_URL ?? "http://localhost:3000";

function App() {
    const [analysis, setAnalysis] =
        useState<AnalysisResponse | null>(null);
    const [history, setHistory] = useState<AnalysisResponse[]>([]);
    const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
    const mainScrollRef = useRef<HTMLDivElement | null>(null);

    function handleAnalysisComplete(
        result: AnalysisResponse,
    ) {
        setAnalysis(result);
        setHistory((prev) => {
            const key = `${result.repository}#${result.change_request_number}`;
            const filtered = prev.filter(
                (item) => `${item.repository}#${item.change_request_number}` !== key,
            );
            return [result, ...filtered].slice(0, 8);
        });

        window.setTimeout(() => {
            document
                .getElementById("analysis-results")
                ?.scrollIntoView({
                    behavior: "smooth",
                    block: "start",
                });
        }, 50);
    }

    function handleNewAnalysis() {
        setAnalysis(null);
        mainScrollRef.current?.scrollTo({ top: 0, behavior: "smooth" });
        window.setTimeout(() => {
            const input = document.querySelector<HTMLInputElement>(
                ".analysis-form input[type='url']",
            );
            input?.focus();
        }, 80);
    }

    function scrollToSection(id: string) {
        document.getElementById(id)?.scrollIntoView({
            behavior: "smooth",
            block: "start",
        });
    }

    return (
        <div className="app-shell">
            <div className="ambient ambient-one" />
            <div className="ambient ambient-two" />
            <Header />

            <div className="workspace-body">
                <aside
                    className={`sidebar ${sidebarCollapsed ? "is-collapsed" : ""}`}
                    aria-label="Deployment Risk Analyzer navigation"
                >
                    <div className="sidebar-header">
                        {!sidebarCollapsed && (
                            <span className="sidebar-kicker">RISK ANALYZER</span>
                        )}
                        <button
                            type="button"
                            className="sidebar-toggle"
                            onClick={() => setSidebarCollapsed((prev) => !prev)}
                            title={sidebarCollapsed ? "Expand sidebar" : "Collapse sidebar"}
                            aria-label={sidebarCollapsed ? "Expand sidebar" : "Collapse sidebar"}
                        >
                            {sidebarCollapsed ? (
                                <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                                    <rect width="18" height="18" x="3" y="3" rx="2" />
                                    <path d="M9 3v18" />
                                    <path d="m14 9 3 3-3 3" />
                                </svg>
                            ) : (
                                <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                                    <rect width="18" height="18" x="3" y="3" rx="2" />
                                    <path d="M9 3v18" />
                                    <path d="m16 15-3-3 3-3" />
                                </svg>
                            )}
                        </button>
                    </div>

                    <div className="sidebar-cta-wrap">
                        {sidebarCollapsed ? (
                            <button
                                type="button"
                                onClick={handleNewAnalysis}
                                className="sidebar-cta-icon"
                                title="New Analysis"
                            >
                                +
                            </button>
                        ) : (
                            <button
                                type="button"
                                onClick={handleNewAnalysis}
                                className="sidebar-cta"
                            >
                                + New Analysis
                            </button>
                        )}
                    </div>

                    <nav className="sidebar-nav">
                        {!sidebarCollapsed && (
                            <div className="sidebar-section-label">Sections</div>
                        )}
                        <button
                            type="button"
                            onClick={() => scrollToSection("analysis-input")}
                            className={`sidebar-item ${!analysis ? "is-active accent-green" : ""}`}
                            title="Analyze Change"
                        >
                            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                                <path d="M20 13c0 5-3.5 7.5-7.66 8.95a1 1 0 0 1-.67-.01C7.5 20.5 4 18 4 13V6a1 1 0 0 1 1-1c2 0 4.5-1.2 6.24-2.72a1.17 1.17 0 0 1 1.52 0C14.51 3.81 17 5 19 5a1 1 0 0 1 1 1z" />
                                <path d="m9 12 2 2 4-4" />
                            </svg>
                            {!sidebarCollapsed && <span>Analyze PR / MR</span>}
                        </button>

                        {analysis && (
                            <button
                                type="button"
                                onClick={() => scrollToSection("analysis-results")}
                                className="sidebar-item is-active accent-green"
                                title="Current Risk Report"
                            >
                                <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                                    <path d="M3 3v16a2 2 0 0 0 2 2h16" />
                                    <path d="m19 9-5 5-4-4-3 3" />
                                </svg>
                                {!sidebarCollapsed && <span>Risk Report</span>}
                            </button>
                        )}

                        {!sidebarCollapsed && history.length > 0 && (
                            <>
                                <div className="sidebar-section-label" style={{ marginTop: 10 }}>
                                    Recent Checks
                                </div>
                                {history.map((item) => {
                                    const active =
                                        analysis?.repository === item.repository &&
                                        analysis?.change_request_number === item.change_request_number;
                                    return (
                                        <button
                                            key={`${item.repository}#${item.change_request_number}`}
                                            type="button"
                                            onClick={() => setAnalysis(item)}
                                            className={`sidebar-history-item ${active ? "is-active" : ""}`}
                                        >
                                            <strong>#{item.change_request_number} · {item.repository}</strong>
                                            <span>{item.overall_level} · {item.overall_score}/100</span>
                                        </button>
                                    );
                                })}
                            </>
                        )}
                    </nav>

                    <div className="sidebar-apps">
                        {!sidebarCollapsed && (
                            <div className="sidebar-section-label">Connected Apps</div>
                        )}
                        <a
                            href={surfaceUrl}
                            className="sidebar-app-link"
                            title="Developer Surface Home"
                        >
                            <span className="app-dot dot-blue" />
                            {!sidebarCollapsed && (
                                <>
                                    <span>Developer Surface</span>
                                    <small>:3001</small>
                                </>
                            )}
                        </a>
                        <a
                            href={codebaseUrl}
                            className="sidebar-app-link"
                            title="AI Codebase Assistant"
                        >
                            <span className="app-dot dot-blue" />
                            {!sidebarCollapsed && (
                                <>
                                    <span>Codebase UI</span>
                                    <small>:3000</small>
                                </>
                            )}
                        </a>
                    </div>
                </aside>

                <div className="main-scroll" ref={mainScrollRef}>
                    <PageContainer>
                        <section className="hero-section">
                            <div>
                                <p className="eyebrow">
                                    CHANGE SAFETY · DEPLOYMENT INTELLIGENCE
                                </p>

                                <h2>
                                    Understand deployment risk before{" "}
                                    <span>shipping the change.</span>
                                </h2>

                                <p className="hero-description">
                                    Analyze GitHub and GitLab changes using
                                    deterministic risk signals, historical
                                    deployment outcomes, service ownership,
                                    and AI-assisted recommendations.
                                </p>
                            </div>
                        </section>

                        <section id="analysis-input" className="analysis-section">
                            <div className="section-heading">
                                <div>
                                    <p className="card-label">
                                        Change Analysis
                                    </p>

                                    <h3>
                                        Analyze a pull or merge request
                                    </h3>

                                    <p className="section-description">
                                        Paste a GitHub Pull Request or GitLab
                                        Merge Request URL. The analyzer will
                                        automatically identify the repository,
                                        service, and change request.
                                    </p>
                                </div>
                            </div>

                            <AnalysisForm
                                onAnalysisComplete={
                                    handleAnalysisComplete
                                }
                            />
                        </section>

                        {analysis ? (
                            <section
                                id="analysis-results"
                                className="results-section"
                            >
                                <div className="results-header">
                                    <div>
                                        <p className="section-label">
                                            Analysis Results
                                        </p>

                                        <h2>
                                            Deployment risk assessment
                                        </h2>

                                        <p>
                                            Deterministic risk scoring enriched
                                            with historical intelligence and AI
                                            analysis.
                                        </p>
                                    </div>

                                    <div className="results-change-types">
                                        {analysis.change_types.map((type) => (
                                            <span key={type}>
                                                {type.replaceAll("_", " ")}
                                            </span>
                                        ))}
                                    </div>
                                </div>

                                <RiskSummary analysis={analysis} />

                                <BreakingChanges
                                    breakingChanges={
                                        analysis.breaking_changes ?? []
                                    }
                                />

                                <div className="results-grid">
                                    {analysis.service_assessments.length > 0 ? (
                                        <RiskFactors
                                            factors={
                                                analysis
                                                    .service_assessments[0]
                                                    .factors
                                            }
                                        />
                                    ) : (
                                        <RiskFactors factors={[]} />
                                    )}

                                    <section className="dashboard-card">
                                        <p className="card-label">
                                            Change Summary
                                        </p>

                                        <h3>Change surface</h3>

                                        <div className="summary-metrics">
                                            <div>
                                                <strong>
                                                    {analysis.files_changed}
                                                </strong>

                                                <span>
                                                    Files changed
                                                </span>
                                            </div>

                                            <div>
                                                <strong>
                                                    +{analysis.lines_added}
                                                </strong>

                                                <span>
                                                    Lines added
                                                </span>
                                            </div>

                                            <div>
                                                <strong>
                                                    -{analysis.lines_deleted}
                                                </strong>

                                                <span>
                                                    Lines deleted
                                                </span>
                                            </div>
                                        </div>

                                        <div className="signal-list">
                                            {analysis.risk_signals.map(
                                                (signal) => (
                                                    <span key={signal}>
                                                        {signal.replaceAll(
                                                            "_",
                                                            " ",
                                                        )}
                                                    </span>
                                                ),
                                            )}
                                        </div>
                                    </section>
                                </div>

                                <ChangedFiles
                                    files={analysis.changed_files}
                                />

                                {analysis.service_assessments.map(
                                    (assessment) => (
                                        <HistoricalIntelligence
                                            key={assessment.service}
                                            intelligence={
                                                assessment.historical_intelligence
                                            }
                                        />
                                    ),
                                )}

                                <AIInsights
                                    explanation={
                                        analysis.ai_explanation
                                    }
                                    recommendation={
                                        analysis.ai_recommendation
                                    }
                                />
                            </section>
                        ) : (
                            <section className="dashboard-grid">
                                <article className="dashboard-card risk-engine-card">
                                    <div className="risk-engine-info">
                                        <button
                                            type="button"
                                            className="risk-info-button"
                                            aria-label="Show risk level definitions"
                                        >
                                            i
                                        </button>

                                        <div className="risk-level-tooltip">
                                            <p className="risk-level-tooltip-title">
                                                Risk levels
                                            </p>

                                            <div className="risk-level-tooltip-row">
                                                <span>0–24</span>
                                                <strong className="risk-low">Low</strong>
                                            </div>

                                            <div className="risk-level-tooltip-row">
                                                <span>25–49</span>
                                                <strong className="risk-medium">Medium</strong>
                                            </div>

                                            <div className="risk-level-tooltip-row">
                                                <span>50–74</span>
                                                <strong className="risk-high">High</strong>
                                            </div>

                                            <div className="risk-level-tooltip-row">
                                                <span>75–100</span>
                                                <strong className="risk-critical">Critical</strong>
                                            </div>
                                        </div>
                                    </div>

                                    <p className="card-label">
                                        Risk Engine
                                    </p>

                                    <h3>
                                        Deterministic scoring
                                    </h3>

                                    <p>
                                        Risk scores are calculated from
                                        explicit engineering signals
                                        rather than being determined by
                                        the language model.
                                    </p>

                                    <div className="metric-row">
                                        <div>
                                            <strong>100</strong>
                                            <span>
                                                Maximum score
                                            </span>
                                        </div>

                                        <div>
                                            <strong>4</strong>
                                            <span>
                                                Risk levels
                                            </span>
                                        </div>
                                    </div>
                                </article>

                                <article className="dashboard-card">
                                    <p className="card-label">
                                        Historical Intelligence
                                    </p>

                                    <h3>
                                        Learn from deployment history
                                    </h3>

                                    <p>
                                        Deployment outcomes and incidents
                                        provide additional context for
                                        current change risk.
                                    </p>

                                    <div className="feature-list">
                                        <span>Deployments</span>
                                        <span>Rollbacks</span>
                                        <span>Incidents</span>
                                    </div>
                                </article>

                                <article className="dashboard-card wide-card">
                                    <p className="card-label">
                                        AI Assistance
                                    </p>

                                    <h3>
                                        Context-aware recommendations
                                    </h3>

                                    <p>
                                        Gemini explains the evidence behind
                                        the deterministic risk assessment
                                        and provides actionable deployment
                                        recommendations.
                                    </p>
                                </article>
                            </section>
                        )}
                    </PageContainer>
                </div>
            </div>

            <footer className="footer">
                <span>
                    <span className="footer-mark" aria-hidden="true">
                        <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                            <path d="M12.83 2.18a2 2 0 0 0-1.66 0L2.6 6.08a1 1 0 0 0 0 1.83l8.58 3.91a2 2 0 0 0 1.66 0l8.58-3.9a1 1 0 0 0 0-1.83z" />
                            <path d="M2 12a1 1 0 0 0 .58.91l8.6 3.91a2 2 0 0 0 1.65 0l8.58-3.9A1 1 0 0 0 22 12" />
                            <path d="M2 17a1 1 0 0 0 .58.91l8.6 3.91a2 2 0 0 0 1.65 0l8.58-3.9A1 1 0 0 0 22 17" />
                        </svg>
                    </span>
                    Developer Surface · Deployment Risk Analyzer
                </span>
                <span>One starting point for your AI engineering tools</span>
            </footer>
        </div>
    );
}

export default App;
