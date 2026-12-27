export default function CartPanel({ cart, loading, onUpdate, onRemove, onPreview }) {
  const items = cart?.items || []
  return (
    <aside className="cart-panel">
      <div className="panel-heading">
        <div>
          <p className="eyebrow">Your order</p>
          <h2>Cart <span>{cart?.item_count || 0}</span></h2>
        </div>
        {loading && <span className="spinner small" aria-label="Loading" />}
      </div>
      {items.length === 0 ? (
        <div className="empty-cart">
          <div className="empty-icon">🍽</div>
          <h3>Your cart is empty</h3>
          <p>Explore a restaurant menu and add something delicious.</p>
        </div>
      ) : (
        <>
          <div className="cart-items">
            {items.map((item) => (
              <div className="cart-item" key={item.dish_id}>
                <div className="cart-item-main">
                  <h4>{item.dish_name}</h4>
                  <p>₹{Number(item.unit_price).toFixed(2)}</p>
                </div>
                <div className="quantity-control">
                  <button
                    aria-label={`Decrease ${item.dish_name}`}
                    onClick={() => item.quantity > 1
                      ? onUpdate(item.dish_id, item.quantity - 1)
                      : onRemove(item.dish_id)}
                  >−</button>
                  <span>{item.quantity}</span>
                  <button
                    aria-label={`Increase ${item.dish_name}`}
                    onClick={() => onUpdate(item.dish_id, item.quantity + 1)}
                  >+</button>
                </div>
                <button className="remove-button" onClick={() => onRemove(item.dish_id)}>Remove</button>
              </div>
            ))}
          </div>
          <div className="cart-summary">
            <div><span>Subtotal</span><strong>₹{Number(cart.total_amount).toFixed(2)}</strong></div>
            <p>Delivery fee calculated at checkout</p>
            <button className="primary-button full" onClick={onPreview}>Review order</button>
          </div>
        </>
      )}
    </aside>
  )
}