const surfaceUrl =
    import.meta.env.VITE_SURFACE_URL ?? "http://localhost:3001";

function Header() {
    return (
        <header className="topbar">
            <div className="brand">
                <span className="brand-mark" aria-hidden="true">
                    <svg
                        width="21"
                        height="21"
                        viewBox="0 0 24 24"
                        fill="none"
                        stroke="currentColor"
                        strokeWidth="2"
                        strokeLinecap="round"
                        strokeLinejoin="round"
                    >
                        <path d="M20 13c0 5-3.5 7.5-7.66 8.95a1 1 0 0 1-.67-.01C7.5 20.5 4 18 4 13V6a1 1 0 0 1 1-1c2 0 4.5-1.2 6.24-2.72a1.17 1.17 0 0 1 1.52 0C14.51 3.81 17 5 19 5a1 1 0 0 1 1 1z" />
                        <path d="m9 12 2 2 4-4" />
                    </svg>
                </span>
                <div className="brand-copy">
                    <strong>Deployment Risk Analyzer</strong>
                    <small>Developer Surface · Change Safety</small>
                </div>
            </div>

            <div className="topbar-right">
                <a className="portal-link" href={surfaceUrl}>
                    Developer Surface ↗
                </a>
                <div className="header-status">
                    <span className="status-dot" />
                    <span className="status-label">Local · :5173</span>
                </div>
                <div className="avatar">AS</div>
            </div>
        </header>
    );
}

export default Header;
