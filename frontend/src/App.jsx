import { useCallback, useEffect, useRef, useState } from 'react'
import Login from './pages/Login'
import Signup from './pages/Signup'
import Profile from './pages/Profile'
import GenieChat from './pages/GenieChat'
import RestaurantCard from './components/RestaurantCard'
import CartPanel from './components/CartPanel'
import OrderTracker from './components/OrderTracker'
import { isAuthenticated, setToken, restaurantApi, cartApi, orderApi } from './services/api'

function App() {
  const [authenticated, setAuthenticated] = useState(isAuthenticated())
  const [authView, setAuthView] = useState('login')
  const [activeView, setActiveView] = useState('discover')
  const [restaurants, setRestaurants] = useState([])
  const [selectedRestaurant, setSelectedRestaurant] = useState(null)
  const [menu, setMenu] = useState([])
  const menuSectionRef = useRef(null)
  const [cart, setCart] = useState(null)
  const [preview, setPreview] = useState(null)
  const [order, setOrder] = useState(null)
  const [filters, setFilters] = useState({ city: '', cuisine: '', is_open: '' })
  const [loading, setLoading] = useState({ restaurants: false, menu: false, cart: false, order: false })
  const [error, setError] = useState('')

  function addDishErrorMessage(message) {
    const normalizedMessage = message.toLowerCase()
    if (normalizedMessage.includes('cart contains items from another restaurant')) {
      return 'Your cart already contains items from another restaurant. Remove the existing items before adding dishes from this restaurant.'
    }
    if (normalizedMessage.includes('does not match your vegetarian preference')) {
      return "This dish doesn't match your vegetarian preference. Update your diet preference in your profile or choose a vegetarian dish."
    }
    return message
  }

  const refreshCart = useCallback(async () => {
    if (!isAuthenticated()) return
    setLoading((current) => ({ ...current, cart: true }))
    try {
      setCart(await cartApi.get())
    } catch (requestError) {
      setError(requestError.message)
    } finally {
      setLoading((current) => ({ ...current, cart: false }))
    }
  }, [])

  const loadRestaurants = useCallback(async (nextFilters = filters) => {
    setLoading((current) => ({ ...current, restaurants: true }))
    setError('')
    try {
      setRestaurants(await restaurantApi.list(nextFilters))
    } catch (requestError) {
      setError(requestError.message)
    } finally {
      setLoading((current) => ({ ...current, restaurants: false }))
    }
  }, [filters])

  useEffect(() => {
    const expired = () => {
      setAuthenticated(false)
      setCart(null)
      setOrder(null)
    }
    window.addEventListener('twiggy:auth-expired', expired)
    return () => window.removeEventListener('twiggy:auth-expired', expired)
  }, [])

  useEffect(() => {
    if (authenticated) {
      loadRestaurants()
      refreshCart()
    }
  }, [authenticated, loadRestaurants, refreshCart])

  useEffect(() => {
    if (!loading.menu && menu.length > 0) {
      menuSectionRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' })
    }
  }, [loading.menu, menu])

  async function exploreRestaurant(restaurant) {
    setSelectedRestaurant(restaurant)
    setMenu([])
    setLoading((current) => ({ ...current, menu: true }))
    setError('')
    try {
      const response = await restaurantApi.menu(restaurant.id)
      // Normalize response: API may return direct array or object { dishes: [...] } or { menu: [...] }
      setMenu(Array.isArray(response) ? response : (response?.dishes || response?.menu || []))
    } catch (requestError) {
      setError(requestError.message)
    } finally {
      setLoading((current) => ({ ...current, menu: false }))
    }
  }

  async function addDish(dish) {
    setLoading((current) => ({ ...current, cart: true }))
    setError('')
    try {
      setCart(await cartApi.add(dish.id))
    } catch (requestError) {
      setError(addDishErrorMessage(requestError.message))
    } finally {
      setLoading((current) => ({ ...current, cart: false }))
    }
  }

  async function updateCart(dishId, quantity) {
    setLoading((current) => ({ ...current, cart: true }))
    try {
      setCart(await cartApi.update(dishId, quantity))
    } catch (requestError) {
      setError(requestError.message)
    } finally {
      setLoading((current) => ({ ...current, cart: false }))
    }
  }

  async function removeCart(dishId) {
    setLoading((current) => ({ ...current, cart: true }))
    try {
      setCart(await cartApi.remove(dishId))
      setPreview(null)
    } catch (requestError) {
      setError(requestError.message)
    } finally {
      setLoading((current) => ({ ...current, cart: false }))
    }
  }

  async function previewOrder() {
    setLoading((current) => ({ ...current, order: true }))
    setError('')
    try {
      setPreview(await orderApi.preview())
    } catch (requestError) {
      setError(requestError.message.toLowerCase().includes('default delivery address')
        ? 'Please add a default delivery address in Profile → Delivery Address, then review your order again.'
        : requestError.message)
    } finally {
      setLoading((current) => ({ ...current, order: false }))
    }
  }

  async function placeOrder(confirmHighValue = false) {
    if (!preview) return
    setLoading((current) => ({ ...current, order: true }))
    setError('')
    try {
      const placed = await orderApi.place(preview.confirmation_token, confirmHighValue)
      setOrder({ ...placed, order_id: placed.id })
      setPreview(null)
      await refreshCart()
      setActiveView('orders')
    } catch (requestError) {
      setError(requestError.message)
      if (requestError.message.toLowerCase().includes('above')) setPreview((current) => ({ ...current, highValue: true }))
    } finally {
      setLoading((current) => ({ ...current, order: false }))
    }
  }

  async function trackOrder() {
    if (!order?.order_id) return
    setLoading((current) => ({ ...current, order: true }))
    try {
      setOrder(await orderApi.track(order.order_id))
    } catch (requestError) {
      setError(requestError.message)
    } finally {
      setLoading((current) => ({ ...current, order: false }))
    }
  }

  async function simulateOrder() {
    if (!order?.order_id) return
    setLoading((current) => ({ ...current, order: true }))
    try {
      setOrder(await orderApi.simulate(order.order_id))
    } catch (requestError) {
      setError(requestError.message)
    } finally {
      setLoading((current) => ({ ...current, order: false }))
    }
  }

  async function cancelOrder() {
    if (!order?.order_id) return
    setLoading((current) => ({ ...current, order: true }))
    try {
      setOrder(await orderApi.cancel(order.order_id))
    } catch (requestError) {
      setError(requestError.message)
    } finally {
      setLoading((current) => ({ ...current, order: false }))
    }
  }

  function applyFilters(event) {
    event.preventDefault()
    loadRestaurants(filters)
  }

  function logout() {
    setToken(null)
    setAuthenticated(false)
    localStorage.removeItem('twiggy_conversation_id')
    localStorage.removeItem('twiggy_user_id')
  }

  if (!authenticated) {
    return authView === 'login'
      ? <Login onAuthenticated={() => setAuthenticated(true)} onSwitch={() => setAuthView('signup')} />
      : <Signup onAuthenticated={() => setAuthenticated(true)} onSwitch={() => setAuthView('login')} />
  }

  return (
    <div className="app-shell">
      <header className="topbar">
        <button className="brand" onClick={() => setActiveView('discover')}>
          <span>✦</span> Twigr
        </button>
        <nav>
          <button className={activeView === 'discover' ? 'active' : ''} onClick={() => setActiveView('discover')}>Discover</button>
          <button className={activeView === 'chat' ? 'active' : ''} onClick={() => setActiveView('chat')}>Genie Chat</button>
          <button className={activeView === 'orders' ? 'active' : ''} onClick={() => setActiveView('orders')}>Orders</button>
          <button className={activeView === 'profile' ? 'active' : ''} onClick={() => setActiveView('profile')}>Profile</button>
        </nav>
        <button className="logout-button" onClick={logout}>Sign out</button>
      </header>

      {error && <div className="global-error" role="alert">{error}<button onClick={() => setError('')}>×</button></div>}

      {activeView === 'discover' && (
        <main className="discover-layout">
          <section className="discovery-content">
            <div className="discovery-heading">
              <div>
                <p className="eyebrow">Restaurants near you</p>
                <h1>Find your next favorite</h1>
              </div>
              <form className="filter-bar" onSubmit={applyFilters}>
                <input aria-label="City" placeholder="City" value={filters.city} onChange={(e) => setFilters({ ...filters, city: e.target.value })} />
                <input aria-label="Cuisine" placeholder="Cuisine" value={filters.cuisine} onChange={(e) => setFilters({ ...filters, cuisine: e.target.value })} />
                <select aria-label="Availability" value={filters.is_open} onChange={(e) => setFilters({ ...filters, is_open: e.target.value })}>
                  <option value="">Any availability</option>
                  <option value="true">Open now</option>
                  <option value="false">Closed</option>
                </select>
                <button className="secondary-button" type="submit">Apply</button>
              </form>
            </div>

            {loading.restaurants ? (
              <div className="loading-state"><span className="spinner" />Loading restaurants...</div>
            ) : (
              <div className="restaurant-grid">
                {restaurants.map((restaurant) => (
                  <RestaurantCard
                    key={restaurant.id}
                    restaurant={restaurant}
                    selected={selectedRestaurant?.id === restaurant.id}
                    onExplore={exploreRestaurant}
                  />
                ))}
                {restaurants.length === 0 && <div className="empty-state">No restaurants match these filters.</div>}
              </div>
            )}

            {selectedRestaurant && (
              <section className="menu-section" ref={menuSectionRef}>
                <div className="menu-heading">
                  <div><p className="eyebrow">Menu</p><h2>{selectedRestaurant.name}</h2></div>
                  <span className={selectedRestaurant.is_open ? 'status-open' : 'status-closed'}>
                    {selectedRestaurant.is_open ? 'Accepting orders' : 'Currently closed'}
                  </span>
                </div>
                {loading.menu ? (
                  <div className="loading-state"><span className="spinner" />Loading menu...</div>
                ) : menu.length === 0 ? (
                  <div className="empty-state">Failed to load menu. Please try again.</div>
                ) : (
                  <div className="dish-grid">
                    {menu.map((dish) => (
                      <article className="dish-card" key={dish.id}>
                        <div className="dish-card-top">
                          <span className={`diet-mark ${dish.veg_type}`}>{dish.veg_type === 'veg' ? 'V' : 'N'}</span>
                          <span>★ {Number(dish.rating).toFixed(1)}</span>
                        </div>
                        <h3>{dish.name}</h3>
                        <p>{dish.prep_minutes} min · Spice {dish.spice_level}/5</p>
                        <div className="allergens">
                          {dish.allergens?.length ? dish.allergens.map((allergen) => <span key={allergen}>{allergen}</span>) : <span>No listed allergens</span>}
                        </div>
                        <div className="dish-footer">
                          <strong>₹{Number(dish.price).toFixed(2)}</strong>
                          <button
                            className="add-button"
                            disabled={!selectedRestaurant.is_open}
                            onClick={() => addDish(dish)}
                          >Add</button>
                        </div>
                      </article>
                    ))}
                  </div>
                )}
              </section>
            )}
          </section>
          <CartPanel cart={cart} loading={loading.cart} onUpdate={updateCart} onRemove={removeCart} onPreview={previewOrder} />
        </main>
      )}

      {activeView === 'chat' && <main className="chat-page"><GenieChat /></main>}
      {activeView === 'orders' && <main className="orders-page"><OrderTracker order={order} onTrack={trackOrder} onSimulate={simulateOrder} onCancel={cancelOrder} /></main>}
      {activeView === 'profile' && <main className="profile-page"><Profile /></main>}

      {preview && (
        <div className="modal-backdrop" role="presentation">
          <section className="order-modal" role="dialog" aria-modal="true" aria-labelledby="preview-title">
            <button className="modal-close" onClick={() => setPreview(null)} aria-label="Close">×</button>
            <p className="eyebrow">Order preview</p>
            <h2 id="preview-title">Confirm your order</h2>
            <div className="preview-restaurant">
              <div><strong>{preview.restaurant_name}</strong><p>{preview.delivery_address}, {preview.delivery_city}</p></div>
              <span>{preview.delivery_eta_minutes} min</span>
            </div>
            <div className="preview-items">
              {preview.items.map((item) => (
                <div key={item.dish_id}><span>{item.quantity} × {item.dish_name}</span><strong>₹{Number(item.subtotal).toFixed(2)}</strong></div>
              ))}
            </div>
            <div className="preview-totals">
              <div><span>Subtotal</span><strong>₹{Number(preview.subtotal).toFixed(2)}</strong></div>
              <div><span>Delivery</span><strong>₹{Number(preview.delivery_fee).toFixed(2)}</strong></div>
              <div className="grand-total"><span>Total</span><strong>₹{Number(preview.total_amount).toFixed(2)}</strong></div>
            </div>
            {preview.highValue && (
              <div className="inline-warning">This order exceeds ₹2,000. Confirm that you want to place it.</div>
            )}
            <div className="modal-actions">
              <button className="secondary-button" onClick={() => setPreview(null)}>Keep shopping</button>
              <button className="primary-button" disabled={loading.order} onClick={() => placeOrder(preview.highValue)}>
                {loading.order ? 'Placing...' : preview.highValue ? 'Confirm & place order' : 'Place order'}
              </button>
            </div>
          </section>
        </div>
      )}
    </div>
  )
}

export default App