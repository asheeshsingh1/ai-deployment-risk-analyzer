import type { BreakingChange } from "../types/analysis";

interface BreakingChangesProps {
    breakingChanges: BreakingChange[];
}

function BreakingChanges({ breakingChanges }: BreakingChangesProps) {
    if (!breakingChanges || breakingChanges.length === 0) {
        return (
            <section className="dashboard-card wide-card breaking-safe-card">
                <div className="section-heading compact-heading">
                    <div>
                        <p className="card-label">Breaking Change Check</p>
                        <h3>No breaking changes flagged</h3>
                    </div>

                    <span className="breaking-pill-safe">0 detected</span>
                </div>

                <p className="muted-text">
                    Diff inspection and AI review did not detect removed public
                    symbols, broken imports, modified routes, destructive schema
                    operations, or broken API contracts.
                </p>
            </section>
        );
    }

    return (
        <section className="dashboard-card wide-card breaking-alert-card">
            <div className="section-heading compact-heading">
                <div>
                    <p className="card-label breaking-label">
                        Breaking Change Review
                    </p>
                    <h3>Breaking changes flagged</h3>
                </div>

                <span className="breaking-pill-danger">
                    {breakingChanges.length}{" "}
                    {breakingChanges.length === 1 ? "issue" : "issues"}
                </span>
            </div>

            <div className="breaking-list">
                {breakingChanges.map((item, index) => (
                    <div
                        className="breaking-item"
                        key={`${item.category}-${item.file_path}-${index}`}
                    >
                        <div className="breaking-item-top">
                            <span
                                className={`breaking-severity severity-${item.severity.toLowerCase()}`}
                            >
                                {item.severity}
                            </span>
                            <span className="breaking-category">
                                {item.category.replaceAll("_", " ")}
                            </span>
                            <code className="breaking-file">
                                {item.file_path}
                            </code>
                        </div>
                        <p className="breaking-summary">{item.summary}</p>
                        {item.evidence && (
                            <pre className="breaking-evidence">
                                <code>{item.evidence}</code>
                            </pre>
                        )}
                    </div>
                ))}
            </div>
        </section>
    );
}

export default BreakingChanges;
