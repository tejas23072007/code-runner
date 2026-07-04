import Editor from '@monaco-editor/react'

export default function CodeEditor({ value, onChange }) {
  return (
    <Editor
      height="100%"
      theme="vs-dark"
      defaultLanguage="python"
      value={value}
      onChange={(val) => onChange(val ?? '')}
      options={{
        fontSize: 14,
        minimap: { enabled: false },
        scrollBeyondLastLine: false,
        padding: { top: 12 },
        automaticLayout: true,
        lineNumbers: 'on',
        renderLineHighlight: 'line',
        suggestOnTriggerCharacters: false,
        tabSize: 4,
      }}
    />
  )
}
