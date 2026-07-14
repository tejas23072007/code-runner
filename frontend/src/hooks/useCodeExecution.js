import { useState, useRef, useCallback } from 'react'

function getWsUrl() {
  if (import.meta.env.VITE_WS_URL) return import.meta.env.VITE_WS_URL
  const proto = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
  return `${proto}//${window.location.host}/ws`
}

// custom hook for handling code execution via websocket
export default function useCodeExecution() {
  const [output, setOutput] = useState(null)
  const [loading, setLoading] = useState(false)
  const [running, setRunning] = useState(false)
  const wsRef = useRef(null)

  const runCode = useCallback((code) => {
    if (running) return

    setLoading(true)
    setRunning(true)
    setOutput({ lines: [], running: true })

    const ws = new WebSocket(getWsUrl())
    wsRef.current = ws

    ws.onopen = () => {
      ws.send(JSON.stringify({ type: 'run', code }))
    }

    ws.onmessage = (event) => {
      const msg = JSON.parse(event.data)

      if (msg.type === 'stdout' || msg.type === 'stderr') {
        setOutput(prev => ({
          ...prev,
          lines: [...(prev?.lines || []), { text: msg.data, type: msg.type }],
        }))
      } else if (msg.type === 'done') {
        setOutput(prev => ({
          ...prev,
          running: false,
          time: msg.time,
          status: msg.status,
        }))
        setLoading(false)
        setRunning(false)
      } else if (msg.type === 'error') {
        setOutput(prev => ({
          ...prev,
          lines: [...(prev?.lines || []), { text: `Error: ${msg.detail}`, type: 'stderr' }],
          running: false,
          status: 'error',
        }))
        setLoading(false)
        setRunning(false)
      }
    }

    ws.onerror = () => {
      setOutput({
        lines: [{ text: 'WebSocket connection failed - is the backend running?', type: 'stderr' }],
        running: false,
        status: 'error',
      })
      setLoading(false)
      setRunning(false)
    }

    ws.onclose = () => {
      wsRef.current = null
      setLoading(false)
      setRunning(false)
    }
  }, [running])

  // send stdin input to the running process
  const sendInput = useCallback((data) => {
    if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify({ type: 'stdin', data }))
    }
  }, [])

  return { output, loading, running, runCode, sendInput }
}
