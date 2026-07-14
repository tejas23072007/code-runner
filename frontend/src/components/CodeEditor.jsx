import Editor from '@monaco-editor/react'

// monaco editor config
const EDITOR_OPTIONS = {
  fontSize: 14,
  fontFamily: "'JetBrains Mono', 'Fira Code', 'Cascadia Code', Consolas, monospace",
  fontLigatures: true,
  minimap: { enabled: false },
  scrollBeyondLastLine: false,
  padding: { top: 16, bottom: 16 },
  automaticLayout: true,
  lineNumbers: 'on',
  renderLineHighlight: 'line',
  suggestOnTriggerCharacters: true,
  tabSize: 4,
  cursorBlinking: 'smooth',
  cursorSmoothCaretAnimation: 'on',
  smoothScrolling: true,
  bracketPairColorization: { enabled: true },
  guides: { bracketPairs: true },
  roundedSelection: true,
  renderWhitespace: 'none',
  overviewRulerBorder: false,
  hideCursorInOverviewRuler: true,
  scrollbar: {
    verticalScrollbarSize: 6,
    horizontalScrollbarSize: 6,
  },
}

export default function CodeEditor({ value, onChange }) {
  return (
    <Editor
      height="100%"
      theme="vs-dark"
      defaultLanguage="python"
      value={value}
      onChange={(val) => onChange(val ?? '')}
      options={EDITOR_OPTIONS}
      loading={
        <div style={{
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          height: '100%',
          background: '#1e1e1e',
          color: '#6b7280',
          fontFamily: 'Inter, sans-serif',
          fontSize: 13,
          gap: 8,
        }}>
          <span className="spinner" />
          Loading editor…
        </div>
      }
    />
  )
}
