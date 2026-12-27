import ChatMessage from './ChatMessage'
import ToolCallTrace from './ToolCallTrace'

export default function ChatWindow({ messages, loading, error, onSend, toolTraces, orderPending, totalAmount }) {
  function submit(event) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    const text = form.get('message')
    if (!text?.trim()) return
    onSend(text)
    event.currentTarget.reset()
  }

  return (
    <div className="chat-layout">
      <section className="chat-window">
        <div className="chat-heading">
          <div className="chat-orb">✦</div>
          <div>
            <p className="eyebrow">AI concierge</p>
            <h2>Genie Chat</h2>
          </div>
          { messages.length === 0 && <span className="not-connected">Not connected</span> }
        </div>
        <div className="chat-feed">
          {messages.length === 0 && (
            <div className="chat-intro">
              <h3>What are you craving?</h3>
              <p>Ask about nearby restaurants, menu choices, dietary needs, or your order.</p>
            </div>
          )}
          {messages.map((message, index) => (
            <ChatMessage key={index} message={message} />
          ))}
          {loading && (
            <div className="chat-message assistant">
              <div className="chat-avatar">TG</div>
              <div className="typing"><span /><span /><span /></div>
            </div>
          )}
          {error && <div className="inline-error">{error}</div>}
        </div>
        <form className="chat-composer" onSubmit={submit}>
          <input name="message" placeholder="Ask Genie..." aria-label="Chat message" />
          <button type="submit" disabled={loading} aria-label="Send message">↑</button>
        </form>
      </section>
      <aside className="trace-panel">
        <p className="eyebrow">Agent activity</p>
        <h2>Tool call trace</h2>
        <ToolCallTrace trace={toolTraces} />
        {orderPending && (
          <div className="order-pending-banner">
            <span>Order pending — total: ₹{Number(totalAmount).toFixed(2)}</span>
          </div>
        )}
      </aside>
    </div>
  )
}