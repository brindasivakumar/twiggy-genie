export default function RestaurantCard({ restaurant, selected, onExplore }) {
  return (
    <article className={`restaurant-card ${selected ? 'selected' : ''}`}>
      <div className="restaurant-card-top">
        <span className={`status-dot ${restaurant.is_open ? 'open' : 'closed'}`}>
          {restaurant.is_open ? 'Open' : 'Closed'}
        </span>
        <span className="rating">★ {Number(restaurant.rating).toFixed(1)}</span>
      </div>
      <h3>{restaurant.name}</h3>
      <p className="muted">{restaurant.cuisine} · {restaurant.city}</p>
      <p className="description">{restaurant.description}</p>
      <div className="card-footer">
        <span>{'₹'.repeat(restaurant.price_band || 1)}</span>
        <button className="text-button" onClick={() => onExplore(restaurant)}>
          Explore menu <span aria-hidden="true">→</span>
        </button>
      </div>
    </article>
  )
}