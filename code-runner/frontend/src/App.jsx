import { useState, useCallback, useEffect, useRef } from 'react'
import Header from './components/Header'
import CodeEditor from './components/CodeEditor'
import OutputPanel from './components/OutputPanel'
import './App.css'

const API_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000'

const DEFAULT_CODE = `print("Hello, World!")`

const MIN_SPLIT_PERCENT = 20
const MAX_SPLIT_PERCENT = 80
const DEFAULT_SPLIT_PERCENT = 50

export default function App() {
  const [code, setCode] = useState(DEFAULT_CODE)
  const [output, setOutput] = useState(null)
  const [loading, setLoading] = useState(false)
  const [backendReady, setBackendReady] = useState(false)
  const [splitPercent, setSplitPercent] = useState(DEFAULT_SPLIT_PERCENT)
  const [isDragging, setIsDragging] = useState(false)
  const panelRef = useRef(null)

  useEffect(() => {
    fetch(`${API_URL}/health`)
      .then(r => r.json())
      .then(d => setBackendReady(d.docker_available === true))
      .catch(() => setBackendReady(false))
  }, [])

  const handleRun = useCallback(async () => {
    setLoading(true)
    setOutput(null)
    try {
      const res = await fetch(`${API_URL}/execute`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ code }),
      })
      const data = await res.json()
      if (!res.ok) {
        setOutput({ status: 'error', stderr: data.detail || `HTTP ${res.status}` })
      } else {
        setOutput(data)
      }
    } catch (err) {
      setOutput({ status: 'error', stderr: `Connection refused — is the backend running?\n(${err.message})` })
    } finally {
      setLoading(false)
    }
  }, [code])

  const handleKeyDown = useCallback((e) => {
    if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') {
      e.preventDefault()
      handleRun()
    }
  }, [handleRun])

  // --- Resizable divider -------------------------------------------------
  const handleDividerMouseDown = useCallback((e) => {
    e.preventDefault()
    setIsDragging(true)
  }, [])

  const handleDividerDoubleClick = useCallback(() => {
    setSplitPercent(DEFAULT_SPLIT_PERCENT)
  }, [])

  useEffect(() => {
    if (!isDragging) return

    const handleMouseMove = (e) => {
      const panel = panelRef.current
      if (!panel) return
      const rect = panel.getBoundingClientRect()
      const rawPercent = ((e.clientX - rect.left) / rect.width) * 100
      const clamped = Math.min(MAX_SPLIT_PERCENT, Math.max(MIN_SPLIT_PERCENT, rawPercent))
      setSplitPercent(clamped)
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
          aria-orientation="vertical"
          aria-label="Resize editor and output panels"
          title="Drag to resize · double-click to reset"
        />
        <div className="output-wrapper" style={{ flex: `1 1 ${100 - splitPercent}%` }}>
          <OutputPanel output={output} loading={loading} />
        </div>
      </div>
    </div>
  )
}
