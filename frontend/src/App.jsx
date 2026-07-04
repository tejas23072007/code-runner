import { useState, useCallback, useEffect } from 'react'
import Header from './components/Header'
import CodeEditor from './components/CodeEditor'
import OutputPanel from './components/OutputPanel'
import './App.css'

const API_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000'

const DEFAULT_CODE = `print("Hello, World!")`

export default function App() {
  const [code, setCode] = useState(DEFAULT_CODE)
  const [output, setOutput] = useState(null)
  const [loading, setLoading] = useState(false)
  const [backendReady, setBackendReady] = useState(false)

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

  return (
    <div className="app" onKeyDown={handleKeyDown} tabIndex={-1}>
      <Header
        onRun={handleRun}
        loading={loading}
        backendReady={backendReady}
      />
      <div className="main-panel">
        <div className="editor-wrapper">
          <CodeEditor value={code} onChange={setCode} />
        </div>
        <div className="divider" />
        <div className="output-wrapper">
          <OutputPanel output={output} loading={loading} />
        </div>
      </div>
    </div>
  )
}
