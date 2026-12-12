import { useCallback, useEffect, useState } from "react";
import { decide, getDecisions, getDeliveryOrders, getReviewOrders, updateDelivery } from "../services/fulfillmentService";
import { getApiError } from "../utils/validators";
import { formatDateTime, formatMoney } from "../utils/formatters";
import "../styles/shopping.css";

export default function FulfillmentDashboard({ role }) {
  const isManager = role === "manager";
  const [orders, setOrders] = useState([]);
  const [filters, setFilters] = useState({ order_id: "", order_date: "", delivery_status: "" });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [reasons, setReasons] = useState({});
  const [history, setHistory] = useState({});

  const fetchOrders = useCallback(() => {
    const params = Object.fromEntries(Object.entries(filters).filter(([, value]) => value));
    return isManager ? getReviewOrders() : getDeliveryOrders(params);
  }, [filters, isManager]);
  useEffect(() => {
    let active = true;
    fetchOrders().then(data => {
      if (active) { setOrders(data); setError(""); }
    }).catch(err => {
      if (active) setError(getApiError(err, "Unable to load orders."));
    });
    return () => { active = false; };
  }, [fetchOrders]);

  async function act(operation) {
    setBusy(true); setError("");
    try { await operation(); setOrders(await fetchOrders()); setHistory({}); }
    catch (err) { setError(getApiError(err)); }
    finally { setBusy(false); }
  }
  async function showHistory(id) {
    setBusy(true); setError("");
    try {
      const entries = await getDecisions(id);
      setHistory(current => ({ ...current, [id]: entries }));
    } catch (err) { setError(getApiError(err)); }
    finally { setBusy(false); }
  }

  return <section className="shopping-page">
    <h1>{isManager ? "Manager review" : "Delivery orders"}</h1>
    {error && <p className="shopping-error" role="alert">{error}</p>}
    {!isManager && <div>
      <label>Order ID <input type="number" min="1" value={filters.order_id} onChange={e => setFilters({ ...filters, order_id: e.target.value })} /></label>
      <label>Order date (UTC) <input type="date" value={filters.order_date} onChange={e => setFilters({ ...filters, order_date: e.target.value })} /></label>
      <label>Delivery status <select value={filters.delivery_status} onChange={e => setFilters({ ...filters, delivery_status: e.target.value })}>
        <option value="">All</option>{["PENDING", "CONFIRMED", "PROCESSING", "OUT_FOR_DELIVERY", "DELIVERED", "CANCELLED", "UNKNOWN"].map(s => <option key={s} value={s}>{s.replaceAll("_", " ")}</option>)}
      </select></label>
    </div>}
    {orders.length === 0 && <p>No orders found.</p>}
    {orders.map(order => <article className="order-card" key={order.order_id}>
      <h2>Order #{order.order_id}</h2>
      <p>Placed: {formatDateTime(order.order_date)} · {formatMoney(order.total_amount)} · {order.payment_method}</p>
      <p>Delivery: {order.delivery_status.replaceAll("_", " ")}</p>
      {order.billing_address && <p>Address: {Object.values(order.billing_address).join(", ")}</p>}
      {order.cancellation_status && <p>Cancellation: {order.cancellation_status}</p>}
      {order.cancellation_review_status && <p>Cancellation review: {order.cancellation_review_status}</p>}
      {isManager && order.cancellation_review_status === "REQUESTED" && <p>Reviewing this cancellation does not reverse it.</p>}
      {order.return_status && <p>Return: {order.return_status}</p>}
      {order.refund_status && <p>Refund: {order.refund_status.replaceAll("_", " ")}</p>}
      {!isManager && !order.cancellation_status && ["PENDING", "CONFIRMED", "PROCESSING"].includes(order.delivery_status) &&
        <button disabled={busy} onClick={() => act(() => updateDelivery(order.order_id, "OUT_FOR_DELIVERY"))}>Out for delivery</button>}
      {!isManager && !order.cancellation_status && order.delivery_status === "OUT_FOR_DELIVERY" &&
        <button disabled={busy} onClick={() => act(() => updateDelivery(order.order_id, "DELIVERED"))}>Delivered</button>}
      {isManager && <>
        <label>Decision reason <input value={reasons[order.order_id] || ""} maxLength="500" onChange={e => setReasons({ ...reasons, [order.order_id]: e.target.value })} /></label>
        {(order.cancellation_review_status === "REQUESTED" ? ["APPROVE_CANCELLATION", "REJECT_CANCELLATION"] :
          order.return_status === "REQUESTED" ? ["APPROVE_RETURN", "REJECT_RETURN"] :
          order.refund_status === "REVIEW_PENDING" ? ["APPROVE_REFUND", "REJECT_REFUND"] :
          order.refund_status === "MANUAL_PENDING" ? ["COMPLETE_REFUND"] : []).map(action =>
          <button key={action} disabled={busy || !reasons[order.order_id]?.trim()} onClick={() => {
            if (action === "COMPLETE_REFUND" && !window.confirm("Have you confirmed that the manual refund was completed?")) return;
            act(() => decide(order.order_id, action, reasons[order.order_id]));
          }}>{action === "COMPLETE_REFUND" ? "Confirm manual refund completed" : action.replaceAll("_", " ")}</button>)}
        <button disabled={busy} onClick={() => showHistory(order.order_id)}>Show decision history</button>
        {history[order.order_id]?.map(item => <p key={item.id}>{formatDateTime(item.created_at)} · Manager #{item.manager_id} · {item.action.replaceAll("_", " ")}: {item.reason}</p>)}
      </>}
    </article>)}
  </section>;
}
