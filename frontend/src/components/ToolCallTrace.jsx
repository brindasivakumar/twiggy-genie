export default function ToolCallTrace({ trace = [] }) {
  if (!trace.length) {
    return (
      <div className="trace-empty">
        No tool calls yet. MCP and agent activity will appear here.
      </div>
    )
  }
  return (
    <div className="tool-traces">
      {trace.map((tool, index) => (
        <details className="tool-trace" key={`${tool.name}-${index}`} open={tool.status === 'running'}>
          <summary>
            <span className={`trace-status ${tool.status || 'running'}`} />
            <strong>{tool.name || 'Unknown tool'}</strong>
            <span className="trace-state">{tool.status || 'running'}</span>
          </summary>
          <div className="trace-content">
            <div><span>Input</span><pre>{JSON.stringify(tool.input ?? {}, null, 2)}</pre></div>
            <div><span>Output</span><pre>{JSON.stringify(tool.output ?? null, null, 2)}</pre></div>
          </div>
        </details>
      ))}
    </div>
  )
}