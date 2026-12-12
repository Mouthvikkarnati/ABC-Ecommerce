import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { getMyOrders } from "../services/orderService";
import { getApiError } from "../utils/validators";
import { formatDateTime, formatMoney } from "../utils/formatters";
import OrderItemsTable from "../components/OrderItemsTable";
import "../styles/shopping.css";

export default function Orders() {
  const [orders, setOrders] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [expanded, setExpanded] = useState(null);

  useEffect(() => {
    let active = true;
    getMyOrders()
      .then((data) => { if (active) setOrders(Array.isArray(data) ? data : []); })
      .catch((err) => { if (active) setError(getApiError(err, "Unable to load orders.")); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
    //the effect does not rerun because of changing props or state.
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
                    <p>Placed: {formatDateTime(order.order_date)}</p>
                    <p>Delivery: {order.delivery_status?.replaceAll("_", " ")}</p>
                    {order.cancellation_status && <p>Cancellation: {order.cancellation_status}</p>}
                    {order.cancellation_review_status && <p>Cancellation review: {order.cancellation_review_status}</p>}
                    {order.return_status && <p>Return: {order.return_status}</p>}
                    {order.refund_status && <p>Refund: {order.refund_status.replaceAll("_", " ")}</p>}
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
                  <OrderItemsTable items={order.items} />
                </div>

                {/* Only payment details expand/collapse */}
                {isExpanded && (
                  <div className="order-payment-details">
                    <h3>Payment Details</h3>
                    <p>Payment method: {order.payment_method || "—"}</p>
                    <p>Payment status: {order.payment_status || "—"}</p>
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
