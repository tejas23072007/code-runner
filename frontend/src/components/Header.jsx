export default function Header({ onRun, loading, backendReady }) {
  return (
    <div className="header">
      <div className="header-left">
        <span className="logo">{'</>'} Code Runner</span>
        <span className="badge">v1.0.0</span>
        <span className="lang-badge">Python 3.11</span>
      </div>

      <div className="header-right">
        <span className={`status-dot ${backendReady ? 'online' : 'offline'}`} />
        <span className="status-text">
          {backendReady ? 'Sandbox Ready' : 'Backend Offline'}
        </span>
        <kbd className="shortcut-hint">Ctrl+Enter</kbd>
        <button
          className="run-btn"
          onClick={onRun}
          disabled={loading || !backendReady}
        >
          {loading ? (
            <>
              <span className="spinner" />
              Executing...
            </>
          ) : (
            <>
              <svg width="14" height="14" viewBox="0 0 24 24" fill="currentColor">
                <path d="M8 5v14l11-7z" />
              </svg>
              Run Code
            </>
          )}
        </button>
      </div>
    </div>
  )
}
