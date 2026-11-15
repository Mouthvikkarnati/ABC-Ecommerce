import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { getMyOrders } from "../services/orderService";
import "../styles/shopping.css";

const formatMoney = (value) => `$${Number(value ?? 0).toFixed(2)}`;
const formatDate = (value) => value ? new Date(value).toLocaleString() : "—";
const getError = (err) => typeof err.response?.data?.detail === "string"
  ? err.response.data.detail : "Unable to load orders.";

export default function Orders() {
  const [orders, setOrders] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [expanded, setExpanded] = useState(null);

  useEffect(() => {
    let active = true;
    getMyOrders()
      .then((data) => { if (active) setOrders(Array.isArray(data) ? data : []); })
      .catch((err) => { if (active) setError(getError(err)); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, []);

  const toggleDetails = (orderId) => {
    setExpanded((previous) => previous === orderId ? null : orderId);
  };

  return (
    <section className="shopping-page">
      <h1>My Orders</h1>
      {error && <p className="shopping-error" role="alert">{error}</p>}
      {loading ? <p>Loading orders...</p> : orders.length === 0 ? (
        <p>You have no completed orders yet.</p>
      ) : (
        <div className="orders-list">
          {orders.map((order) => {
            const isExpanded = expanded === order.order_id;
            return (
              <article className="order-card" key={order.order_id}>
                <div className="order-heading">
                  <div>
                    <h2>Order #{order.order_id}</h2>
                    <p>Placed: {formatDate(order.order_date)}</p>
                  </div>
                  <strong>{formatMoney(order.total_amount)}</strong>
                </div>
                <div className="order-actions">
                  <button type="button" onClick={() => toggleDetails(order.order_id)} aria-expanded={isExpanded}>
                    {isExpanded ? "Hide Details" : "View Details"}
                  </button>
                  <Link className="order-details-link" to={`/orders/${order.order_id}`}>
                    Open Order Page
                  </Link>
                </div>
                {/* Order items stay visible at all times */}
                <div className="order-expanded">
                  <h3>Order Items</h3>
                  <div className="shopping-table-wrap">
                    <table className="shopping-table">
                      <thead>
                        <tr><th>Product</th><th>Quantity</th><th>Price</th><th>Subtotal</th></tr>
                      </thead>
                      <tbody>
                        {(order.items || []).map((item, index) => (
                          <tr key={item.order_detail_id ?? index}>
                            <td>{item.product_name}</td>
                            <td>{item.quantity}</td>
                            <td>{formatMoney(item.price)}</td>
                            <td>{formatMoney(item.sub_total)}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>

                {/* Only payment details expand/collapse */}
                {isExpanded && (
                  <div className="order-payment-details">
                    <h3>Payment Details</h3>
                    <p>Payment method: {order.payment_method || "—"}</p>
                    <p>Transaction ID: {order.transaction_id || "—"}</p>
                    <p>UTR: {order.utr_number || "—"}</p>
                  </div>
                )}
              </article>
            );
          })}
        </div>
      )}
    </section>
  );
}
