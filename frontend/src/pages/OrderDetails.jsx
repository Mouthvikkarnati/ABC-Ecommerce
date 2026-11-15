import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { getMyOrders } from "../services/orderService";
import Loader from "../components/Loader";
import "../styles/shopping.css";
import "../styles/order-details.css";

const money = (value) => `$${Number(value ?? 0).toFixed(2)}`;
const dateText = (value) => value ? new Date(value).toLocaleString() : "—";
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

  useEffect(() => {
    let active = true;
    getMyOrders()
      .then((data) => {
        if (active) setOrder((Array.isArray(data) ? data : []).find((item) => String(item.order_id) === String(orderId)) ?? null);
      })
      .catch((err) => {
        if (active) setError(typeof err.response?.data?.detail === "string" ? err.response.data.detail : "Unable to load order.");
      })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [orderId]);

  if (loading) return <Loader label="Loading order details..." />;
  if (error) return <section className="shopping-page"><p className="shopping-error" role="alert">{error}</p><Link to="/orders">← My Orders</Link></section>;
  if (!order) return <section className="shopping-page"><p>Order not found in your order history.</p><Link to="/orders">← My Orders</Link></section>;

  return <section className="shopping-page order-detail-page">
    <Link className="order-back-link" to="/orders">← My Orders</Link>
    <article className="order-detail-card">
      <header className="order-detail-heading">
        <h1>Order #{order.order_id}</h1>
        <span>{shortDate(order.order_date)}</span>
      </header>
      <p className="order-placed">Placed: {dateText(order.order_date)}</p>

      <section className="order-detail-section">
        <h2>Payment details</h2>
        <p>Payment method: {order.payment_method || "—"}</p>
        <p>Transaction ID: {order.transaction_id || "—"}</p>
        <p>UTR: {order.utr_number || "—"}</p>
      </section>

      <section className="order-detail-section">
        <h2>Billing address</h2>
        <BillingAddress address={order.billing_address} />
      </section>

      <section className="order-detail-section">
        <h2>Order items</h2>
        <div className="shopping-table-wrap">
          <table className="shopping-table order-detail-table">
            <thead><tr><th>Product</th><th>Quantity</th><th>Price</th><th>Subtotal</th></tr></thead>
            <tbody>
              {(order.items || []).map((item, index) => <tr key={item.order_detail_id ?? index}>
                <td>{item.product_name}</td>
                <td>{item.quantity}</td>
                <td>{money(item.price)}</td>
                <td>{money(item.sub_total)}</td>
              </tr>)}
            </tbody>
          </table>
        </div>
        <p className="order-detail-total">Total: {money(order.total_amount)}</p>
      </section>
    </article>
  </section>;
}
