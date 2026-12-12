import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { getMyOrders } from "../services/orderService";
import { cancelOrder, requestReturn } from "../services/fulfillmentService";
import Loader from "../components/Loader";
import { getApiError } from "../utils/validators";
import { formatDateTime, formatMoney } from "../utils/formatters";
import OrderItemsTable from "../components/OrderItemsTable";
import "../styles/shopping.css";
import "../styles/order-details.css";

const shortDate = (value) => value ? new Date(value).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" }) : "—";

function BillingAddress({ address }) {
  if (!address) return <p className="order-muted">Billing address is not available in the order history response.</p>;
  if (typeof address === "string") return <p>{address}</p>;
  return <address className="order-address">
    {address.name && <div>{address.name}</div>}
    {address.line1 && <div>{address.line1}</div>}
    {(address.city || address.postal_code) && <div>{[address.city, address.postal_code].filter(Boolean).join(", ")}</div>}
    {address.country && <div>{address.country}</div>}
  </address>;
}

export default function OrderDetails() {
  const { orderId } = useParams();
  return <OrderDetailsContent key={orderId} orderId={orderId} />;
}

function OrderDetailsContent({ orderId }) {
  const [order, setOrder] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    let active = true;
    getMyOrders()
      .then((data) => {
        if (active) setOrder((Array.isArray(data) ? data : []).find((item) => String(item.order_id) === String(orderId)) ?? null);
      })
      .catch((err) => {
        if (active) setError(getApiError(err, "Unable to load order."));
      })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [orderId]);

  if (loading) return <Loader label="Loading order details..." />;
  if (error && !order) return <section className="shopping-page"><p className="shopping-error" role="alert">{error}</p><Link to="/orders">← My Orders</Link></section>;
  if (!order) return <section className="shopping-page"><p>Order not found in your order history.</p><Link to="/orders">← My Orders</Link></section>;

  async function act(action) {
    setBusy(true); setError("");
    try {
      const updated = await action(order.order_id);
      setOrder(current => ({ ...current, ...updated }));
    } catch (err) { setError(getApiError(err)); }
    finally { setBusy(false); }
  }

  return <section className="shopping-page order-detail-page">
    <Link className="order-back-link" to="/orders">← My Orders</Link>
    <article className="order-detail-card">
      <header className="order-detail-heading">
        <h1>Order #{order.order_id}</h1>
        <span>{shortDate(order.order_date)}</span>
      </header>
      <p className="order-placed">Placed: {formatDateTime(order.order_date)}</p>
      {error && <p className="shopping-error" role="alert">{error}</p>}
      <section className="order-detail-section">
        <h2>Delivery and requests</h2>
        <p>Delivery: {order.delivery_status?.replaceAll("_", " ")}</p>
        {order.delivered_at && <p>Delivered: {formatDateTime(order.delivered_at)}</p>}
        {order.cancellation_status && <p>Cancellation: {order.cancellation_status}</p>}
        {order.cancellation_review_status && <p>Cancellation review: {order.cancellation_review_status}</p>}
        {order.return_status && <p>Return: {order.return_status}</p>}
        {order.refund_status && <p>Refund: {order.refund_status.replaceAll("_", " ")}</p>}
        {order.can_cancel &&
          <button type="button" disabled={busy} onClick={() => act(cancelOrder)}>Cancel order</button>}
        {order.can_return &&
          <button type="button" disabled={busy} onClick={() => act(requestReturn)}>Request return</button>}
      </section>

      <section className="order-detail-section">
        <h2>Payment details</h2>
        <p>Payment method: {order.payment_method || "—"}</p>
        <p>Payment status: {order.payment_status || "—"}</p>
        <p>Transaction ID: {order.transaction_id || "—"}</p>
        <p>UTR: {order.utr_number || "—"}</p>
      </section>

      <section className="order-detail-section">
        <h2>Billing address</h2>
        <BillingAddress address={order.billing_address} />
      </section>

      <section className="order-detail-section">
        <h2>Order items</h2>
        <OrderItemsTable items={order.items} className="shopping-table order-detail-table" />
        <p className="order-detail-total">Total: {formatMoney(order.total_amount)}</p>
      </section>
    </article>
  </section>;
}
