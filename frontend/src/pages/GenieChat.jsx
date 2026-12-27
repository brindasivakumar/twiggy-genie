import ChatWindow from '../components/ChatWindow'
import useChat from '../hooks/useChat'

export default function GenieChat() {
  const { messages, loading, error, send, toolTraces, orderPending, totalAmount } = useChat()
  return <ChatWindow messages={messages} loading={loading} error={error} onSend={send} toolTraces={toolTraces} orderPending={orderPending} totalAmount={totalAmount} />
}