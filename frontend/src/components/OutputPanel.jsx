import { useState, useMemo } from 'react'

function formatOutput(output) {
  if (!output) return { outputLines: [], consoleLines: [] }

  const outputLines = []
  const consoleLines = []

  if (output.stdout) {
    outputLines.push({ text: output.stdout, color: '#d4d4d4' })
  }
  if (output.stderr) {
    outputLines.push({ text: output.stderr, color: '#f48771' })
    consoleLines.push({ text: output.stderr, color: '#f48771' })
  }

  if (output.status === 'time_limit_exceeded') {
    outputLines.push({ text: 'Time Limit Exceeded', color: '#f39c12', bold: true })
  } else if (output.status === 'error') {
    outputLines.push({ text: output.stderr || 'Runtime Error', color: '#f48771', bold: true })
  } else if (output.status === 'success' && outputLines.length === 0) {
    outputLines.push({ text: '(no output)', color: '#6b7280', italic: true })
  }

  if (output.time != null) {
    outputLines.push({ text: `\nTime: ${output.time}s`, color: '#6b7280' })
  }

  return { outputLines, consoleLines }
}

export default function OutputPanel({ output, loading }) {
  const [tab, setTab] = useState('output')
  const { outputLines, consoleLines } = useMemo(() => formatOutput(output), [output])

  const lines = tab === 'output' ? outputLines : consoleLines

  const tabs = [
    { id: 'output', label: 'Output', count: outputLines.length },
    { id: 'console', label: 'Console', count: consoleLines.length },
  ]

  return (
    <div className="output-panel">
      <div className="output-tabs">
        {tabs.map(t => (
          <button
            key={t.id}
            className={`output-tab ${tab === t.id ? 'active' : ''}`}
            onClick={() => setTab(t.id)}
          >
            {t.label}
            {t.count > 0 && <span className="tab-count">{t.count}</span>}
          </button>
        ))}
      </div>

      <div className="output-content">
        {loading ? (
          <div className="output-placeholder">
            <span className="spinner" />
            Running...
          </div>
        ) : lines.length > 0 ? (
          lines.map((line, i) => (
            <div
              key={i}
              className="output-line"
              style={{
                color: line.color,
                fontWeight: line.bold ? 700 : 400,
                fontStyle: line.italic ? 'italic' : 'normal',
              }}
            >
              {line.text}
            </div>
          ))
        ) : (
          <div className="output-placeholder">
            Press <kbd>Run Code</kbd> or <kbd>Ctrl+Enter</kbd> to execute your program
          </div>
        )}
      </div>
    </div>
  )
}
