const STEPS = ['PLACED', 'ACCEPTED', 'PREPARING', 'OUT_FOR_DELIVERY', 'DELIVERED']

export default function OrderTracker({ order, onTrack, onSimulate, onCancel }) {
  if (!order) {
    return (
      <div className="empty-orders">
        <div className="empty-icon">📦</div>
        <h3>No active orders</h3>
        <p>Place an order from your cart to start tracking it here.</p>
      </div>
    )
  }

  const currentIndex = STEPS.indexOf(order.status)
  return (
    <section className="order-tracker">
      <div className="order-header">
        <div>
          <p className="eyebrow">Order #{order.order_id || order.id}</p>
          <h2>{order.status === 'CANCELLED' ? 'Order cancelled' : order.status?.replaceAll('_', ' ')}</h2>
        </div>
        <strong>₹{Number(order.total_amount).toFixed(2)}</strong>
      </div>
      {order.status !== 'CANCELLED' && (
        <div className="order-lifecycle">
          {STEPS.map((step, index) => (
            <div className={`lifecycle-step ${index <= currentIndex ? 'complete' : ''}`} key={step}>
              <span>{index <= currentIndex ? '✓' : index + 1}</span>
              <p>{step.replaceAll('_', ' ')}</p>
            </div>
          ))}
        </div>
      )}
      <div className="order-actions">
        <button className="secondary-button" onClick={onTrack}>Refresh status</button>
        {['PLACED', 'ACCEPTED'].includes(order.status) && (
          <button className="secondary-button danger" onClick={onCancel}>Cancel order</button>
        )}
        {!['DELIVERED', 'CANCELLED'].includes(order.status) && (
          <button className="primary-button" onClick={onSimulate}>Advance status</button>
        )}
      </div>
    </section>
  )
}