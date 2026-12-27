import { useState } from 'react'
import { authApi, setToken, getUserIdFromToken } from '../services/api'

export default function Signup({ onAuthenticated, onSwitch }) {
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  async function handleSubmit(event) {
    event.preventDefault()
    setLoading(true)
    setError('')
    const form = new FormData(event.currentTarget)
    const allergens = form.getAll('allergens')
    try {
      const data = await authApi.signup({
        name: form.get('name'),
        email: form.get('email'),
        password: form.get('password'),
        diet: form.get('diet'),
        allergens,
        default_budget: Number(form.get('budget')),
      })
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
        <p>Personalize your restaurant and dish recommendations.</p>
      </section>
      <section className="auth-card signup-card">
        <div className="auth-logo"><span>✦</span> Twigr</div>
        <h2>Create account</h2>
        {error && <div className="inline-error">{error}</div>}
        <form onSubmit={handleSubmit} className="auth-form">
          <label>Name
            <input name="name" minLength="2" maxLength="100" placeholder="Your name" required />
          </label>
          <label>Email
            <input name="email" type="email" placeholder="you@example.com" required />
          </label>
          <label>Password
            <input name="password" type="password" minLength="8" placeholder="At least 8 characters" required />
          </label>
          <div className="form-row">
            <label>Diet
              <select name="diet" defaultValue="nonveg">
                <option value="veg">Vegetarian</option>
                <option value="nonveg">Non-vegetarian</option>
                <option value="eggetarian">Eggetarian</option>
                <option value="jain">Jain</option>
              </select>
            </label>
            <label>Budget
              <input name="budget" type="number" min="1" defaultValue="500" required />
            </label>
          </div>
          <fieldset>
            <legend>Allergens</legend>
            <div className="allergen-options">
              {['peanut', 'dairy', 'gluten', 'soy', 'sesame'].map((allergen) => (
                <label key={allergen}>
                  <input type="checkbox" name="allergens" value={allergen} />
                  {allergen}
                </label>
              ))}
            </div>
          </fieldset>
          <button className="primary-button full" disabled={loading}>
            {loading ? 'Creating account...' : 'Create account'}
          </button>
        </form>
        <p className="auth-switch">Already have an account? <button onClick={onSwitch}>Sign in</button></p>
      </section>
    </main>
  )
}