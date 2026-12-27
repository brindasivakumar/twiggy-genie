export const AGENT_CHAT_CONFIGURED = true

const API_BASE_URL = import.meta.env.VITE_AGENT_API_BASE_URL || 'http://127.0.0.1:8002'
const TOKEN_KEY = 'twiggy_access_token'
const USER_ID_KEY = 'twiggy_user_id'
const CONVERSATION_ID_KEY = 'twiggy_conversation_id'

function getToken() {
  return localStorage.getItem(TOKEN_KEY)
}

function getUserId() {
  return localStorage.getItem(USER_ID_KEY)
}

function setUserId(userId) {
  localStorage.setItem(USER_ID_KEY, userId)
}

function getConversationId() {
  const userId = getUserId()
  if (userId) {
    // Scope conversation ID by authenticated user
    return `${CONVERSATION_ID_KEY}:${userId}`
  }
  // Never fall back to "default" — generate a fresh per-session ID
  return `${CONVERSATION_ID_KEY}:transient`
}

function setConversationId(conversationId) {
  if (conversationId === ':transient') {
    // Don't persist transient IDs
    localStorage.removeItem(CONVERSATION_ID_KEY)
  } else {
    localStorage.setItem(CONVERSATION_ID_KEY, conversationId)
  }
}

export async function sendAgentMessage(messages) {
  const token = getToken()
  const conversationId = getConversationId()

  // Extract the latest user message from the messages array
  const latestMessage = messages
    .slice()
    .reverse()
    .find((msg) => msg.role === 'user')

  if (!latestMessage) {
    throw new Error('No user message found')
  }

  const headers = {
    'Content-Type': 'application/json',
  }

  if (token) {
    headers.Authorization = `Bearer ${token}`
  }

  let response
  try {
    response = await fetch(`${API_BASE_URL}/chat`, {
      method: 'POST',
      headers,
      body: JSON.stringify({
        message: latestMessage.content,
        conversation_id: conversationId,
      }),
    })
  } catch {
    throw new Error('Cannot reach the Twiggy Genie Agent API. Make sure the backend is running.')
  }

  let data
  const text = await response.text()
  try {
    data = JSON.parse(text)
  } catch {
    data = { message: text }
  }

  if (!response.ok) {
    const detail = data?.detail || data?.message || 'The request could not be completed.'
    throw new Error(detail)
  }

  // Persist conversation_id across messages (scoped by user)
  setConversationId(conversationId)

  // Extract order state from response if present
  const orderPending = data.order_pending
  const totalAmount = data.total_amount

  // Return assistant text and tool traces in a format useChat expects
  return {
    content: data.assistant_text || data.content || '',
    toolCalls: data.tool_traces || [],
    orderPending,
    totalAmount,
  }
}