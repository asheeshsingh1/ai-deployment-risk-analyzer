const surfaceUrl =
    import.meta.env.VITE_SURFACE_URL ?? "http://localhost:3001";

function Header() {
    return (
        <header className="topbar">
            <a
                className="brand"
                href={surfaceUrl}
                title="Back to Developer Surface"
            >
                <span className="brand-mark" aria-hidden="true">
                    <svg
                        width="20"
                        height="20"
                        viewBox="0 0 24 24"
                        fill="none"
                        stroke="currentColor"
                        strokeWidth="2"
                        strokeLinecap="round"
                        strokeLinejoin="round"
                    >
                        <path d="M12.83 2.18a2 2 0 0 0-1.66 0L2.6 6.08a1 1 0 0 0 0 1.83l8.58 3.91a2 2 0 0 0 1.66 0l8.58-3.9a1 1 0 0 0 0-1.83z" />
                        <path d="M2 12a1 1 0 0 0 .58.91l8.6 3.91a2 2 0 0 0 1.65 0l8.58-3.9A1 1 0 0 0 22 12" />
                        <path d="M2 17a1 1 0 0 0 .58.91l8.6 3.91a2 2 0 0 0 1.65 0l8.58-3.9A1 1 0 0 0 22 17" />
                    </svg>
                </span>
                <div className="brand-copy">
                    <strong>Developer Surface</strong>
                    <small>Deployment Risk Analyzer</small>
                </div>
            </a>

            <div className="topbar-right">
                <div className="header-status">
                    <span className="status-dot" />
                    <span className="status-label">Risk Analyzer · :5173</span>
                </div>
                <div className="avatar">AS</div>
            </div>
        </header>
    );
}

export default Header;
