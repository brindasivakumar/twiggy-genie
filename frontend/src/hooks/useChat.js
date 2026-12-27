import { useState } from 'react'
import { sendAgentMessage } from '../services/agent'

export default function useChat() {
  const [messages, setMessages] = useState([])
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [toolTraces, setToolTraces] = useState([])
  const [orderPending, setOrderPending] = useState(false)
  const [totalAmount, setTotalAmount] = useState(0)

  async function send(text) {
    const trimmed = text.trim()
    if (!trimmed || loading) return

    const nextMessages = [...messages, { role: 'user', content: trimmed }]
    setMessages(nextMessages)
    setLoading(true)
    setError('')
    try {
      const response = await sendAgentMessage(nextMessages)
      setMessages((current) => [
        ...current,
        { role: 'assistant', content: response.content, toolCalls: response.toolCalls || [] },
      ])
      setToolTraces(response.toolCalls || [])
      setOrderPending(response.orderPending || false)
      setTotalAmount(response.totalAmount || 0)
    } catch (requestError) {
      setError(requestError.message)
    } finally {
      setLoading(false)
    }
  }

  return { messages, loading, error, send, toolTraces, orderPending, totalAmount }
}