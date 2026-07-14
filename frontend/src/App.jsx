import { useState, useCallback, useEffect, useRef } from 'react'
import Header from './components/Header'
import CodeEditor from './components/CodeEditor'
import OutputPanel from './components/OutputPanel'
import useCodeExecution from './hooks/useCodeExecution'
import './App.css'

const DEFAULT_CODE = `# Welcome to Code Runner!
# Your code runs in a sandboxed Docker container.

def fibonacci(n):
    """Generate the first n Fibonacci numbers."""
    a, b = 0, 1
    result = []
    for _ in range(n):
        result.append(a)
        a, b = b, a + b
    return result

n = 10
fib = fibonacci(n)
print(f"First {n} Fibonacci numbers:")
print(" -> ".join(map(str, fib)))
print(f"\\nSum: {sum(fib)}")
`

export default function App() {
  const [code, setCode] = useState(DEFAULT_CODE)
  const [backendReady, setBackendReady] = useState(false)
  const [splitPercent, setSplitPercent] = useState(50)
  const [isDragging, setIsDragging] = useState(false)
  const panelRef = useRef(null)

  const { output, loading, running, runCode, sendInput } = useCodeExecution()

  // check if backend is running on mount
  useEffect(() => {
    fetch('/api/health')
      .then(r => r.json())
      .then(data => setBackendReady(data.docker_available === true))
      .catch(() => setBackendReady(false))
  }, [])

  const handleRun = useCallback(() => {
    if (!backendReady || running) return
    runCode(code)
  }, [code, backendReady, running, runCode])

  // ctrl+enter shortcut to run code
  const handleKeyDown = useCallback((e) => {
    if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') {
      e.preventDefault()
      handleRun()
    }
  }, [handleRun])

  // resizable panel divider
  const handleDividerMouseDown = useCallback((e) => {
    e.preventDefault()
    setIsDragging(true)
  }, [])

  const handleDividerDoubleClick = useCallback(() => {
    setSplitPercent(50)
  }, [])

  useEffect(() => {
    if (!isDragging) return

    const handleMouseMove = (e) => {
      const panel = panelRef.current
      if (!panel) return
      const rect = panel.getBoundingClientRect()
      const percent = ((e.clientX - rect.left) / rect.width) * 100
      setSplitPercent(Math.min(80, Math.max(20, percent)))
    }

    const handleMouseUp = () => setIsDragging(false)

    window.addEventListener('mousemove', handleMouseMove)
    window.addEventListener('mouseup', handleMouseUp)
    return () => {
      window.removeEventListener('mousemove', handleMouseMove)
      window.removeEventListener('mouseup', handleMouseUp)
    }
  }, [isDragging])

  return (
    <div className="app" onKeyDown={handleKeyDown} tabIndex={-1}>
      <Header
        onRun={handleRun}
        loading={loading}
        backendReady={backendReady}
      />
      <div
        className={`main-panel${isDragging ? ' dragging' : ''}`}
        ref={panelRef}
      >
        <div className="editor-wrapper" style={{ flex: `0 0 ${splitPercent}%` }}>
          <CodeEditor value={code} onChange={setCode} />
        </div>
        <div
          className="divider"
          onMouseDown={handleDividerMouseDown}
          onDoubleClick={handleDividerDoubleClick}
          role="separator"
          title="Drag to resize"
        />
        <div className="output-wrapper" style={{ flex: `1 1 ${100 - splitPercent}%` }}>
          <OutputPanel output={output} onInput={sendInput} loading={loading} />
        </div>
      </div>
    </div>
  )
}
