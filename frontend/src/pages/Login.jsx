import { useState } from 'react'
import { authApi, setToken, getUserIdFromToken } from '../services/api'

export default function Login({ onAuthenticated, onSwitch }) {
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  async function submit(event) {
    event.preventDefault()
    setLoading(true)
    setError('')
    const form = new FormData(event.currentTarget)
    try {
      const data = await authApi.login(form.get('email'), form.get('password'))
      setToken(data.access_token)
      const userId = getUserIdFromToken()
      if (userId) localStorage.setItem('twiggy_user_id', userId)
      onAuthenticated()
    } catch (requestError) {
      setError(requestError.message)
    } finally {
      setLoading(false)
    }
  }

  return (
    <main className="auth-page">
      <section className="auth-brand">
        <div className="brand-mark">TG</div>
        <h1>Good food,<br />without the guesswork.</h1>
        <p>Discover restaurants, build your cart, and let Genie guide the order.</p>
      </section>
      <section className="auth-card">
        <div className="auth-logo"><span>✦</span> Twigr</div>
        <h2>Welcome back</h2>
        <p className="muted">Sign in to continue to Twiggy Genie.</p>
        {error && <div className="inline-error">{error}</div>}
        <form onSubmit={submit} className="auth-form">
          <label>Email
            <input name="email" type="email" placeholder="you@example.com" required />
          </label>
          <label>Password
            <input name="password" type="password" placeholder="Your password" required />
          </label>
          <button className="primary-button full" disabled={loading}>
            {loading ? 'Signing in...' : 'Sign in'}
          </button>
        </form>
        <p className="auth-switch">New to Twigr? <button onClick={onSwitch}>Create account</button></p>
      </section>
    </main>
  )
}