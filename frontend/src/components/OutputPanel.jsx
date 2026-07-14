import { useState, useRef, useEffect, useCallback } from 'react'

// status labels for different results
const STATUS_LABELS = {
  success: '✓ Accepted',
  runtime_error: '✗ Runtime Error',
  time_limit_exceeded: '⏱ Time Limit Exceeded',
  error: '✗ Error',
}

export default function OutputPanel({ output, onInput, loading }) {
  const [inputBuffer, setInputBuffer] = useState('')
  const endRef = useRef(null)

  const lines = output?.lines || []
  const running = output?.running || false
  const status = output?.status
  const hasOutput = lines.length > 0 || status

  const handleKeyDown = useCallback((e) => {
    if (e.key === 'Enter') {
      e.preventDefault()
      if (onInput) {
        onInput(inputBuffer + '\n')
      }
      setInputBuffer('')
    }
  }, [inputBuffer, onInput])

  // auto scroll to bottom on new output
  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [lines])

  const statusClass = status || ''

  return (
    <div className="output-panel">
      <div className="output-header">
        <div className="output-title">
          <span className="output-title-icon">⌸</span>
          Output
        </div>
        <div className="output-meta">
          {status && !running && (
            <span className={`status-badge ${statusClass}`}>
              {STATUS_LABELS[status] || status}
            </span>
          )}
          {output?.time != null && !running && (
            <span className="time-badge">
              {output.time}s
            </span>
          )}
          {loading && (
            <span className="time-badge" style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
              <span className="spinner" style={{ width: 10, height: 10, borderWidth: 1.5 }} />
              Executing…
            </span>
          )}
        </div>
      </div>

      <div className="output-content" onClick={() => {
        if (running) document.querySelector('.stdin-inline-input')?.focus()
      }}>
        {!hasOutput && !loading ? (
          <div className="output-placeholder">
            <div className="placeholder-icon">▶</div>
            <div className="placeholder-text">
              Run your code to see the output here
            </div>
            <div className="placeholder-hint">
              Press <kbd>Ctrl + Enter</kbd> or click <kbd>Run Code</kbd>
            </div>
          </div>
        ) : (
          <>
            {lines.map((line, i) => (
              <div
                key={i}
                className={`output-line ${line.type === 'stderr' ? 'output-line-error' : ''}`}
              >
                {line.text}
              </div>
            ))}

            {running && (
              <>
                <div className="running-indicator">
                  <div className="running-dots">
                    <span /><span /><span />
                  </div>
                  Waiting for input or output…
                </div>
                <div className="stdin-inline">
                  <span className="stdin-cursor">&gt;</span>
                  <input
                    className="stdin-inline-input"
                    type="text"
                    value={inputBuffer}
                    onChange={e => setInputBuffer(e.target.value)}
                    onKeyDown={handleKeyDown}
                    autoFocus
                    spellCheck={false}
                    placeholder="Type input and press Enter…"
                  />
                </div>
              </>
            )}

            <div ref={endRef} />
          </>
        )}
      </div>
    </div>
  )
}
