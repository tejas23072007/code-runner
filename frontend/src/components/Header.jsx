import logo from './logo.jpg'

// header component with run button and status indicator
export default function Header({ onRun, loading, backendReady }) {
  return (
    <header className="header">
      <div className="header-left">
        <div className="logo">
          <span className="logo-icon">
            <img src={logo} alt="Logo" className="logo-img" />
          </span>
          Code Runner
        </div>
        <span className="badge">v1.0</span>
        <span className="lang-badge">
          <svg
            width="12"
            height="12"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="2"
            strokeLinecap="round"
            strokeLinejoin="round"
            style={{ marginRight: 4, verticalAlign: -1 }}
          >
            <polyline points="16 18 22 12 16 6" />
            <polyline points="8 6 2 12 8 18" />
          </svg>
          Python 3.11
        </span>
      </div>

      <div className="header-right">
        <div className="status-indicator">
          <div className="status-dot-wrapper">
            <span
              className={`status-dot ${backendReady ? "online" : "offline"}`}
            />
          </div>
          <span className="status-text">
            {backendReady ? "Sandbox Ready" : "Backend Offline"}
          </span>
        </div>

        <kbd className="shortcut-hint">Ctrl + Enter</kbd>

        <button
          className="run-btn"
          onClick={onRun}
          disabled={loading || !backendReady}
        >
          {loading ? (
            <>
              <span className="spinner" />
              Running…
            </>
          ) : (
            <>
              <svg
                width="14"
                height="14"
                viewBox="0 0 24 24"
                fill="currentColor"
              >
                <path d="M8 5v14l11-7z" />
              </svg>
              Run Code
            </>
          )}
        </button>
      </div>
    </header>
  );
}
