export default function ChatMessage({ message }) {
  return (
    <div className={`chat-message ${message.role}`}>
      <div className="chat-avatar">{message.role === 'user' ? 'YO' : 'TG'}</div>
      <div>
        <p>{message.content}</p>
      </div>
    </div>
  )
}