import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { getCart } from "../services/cartService";
import { startCheckout, processPayment } from "../services/paymentService";
import Loader from "../components/Loader";
import { getApiError } from "../utils/validators";
import "../styles/checkout.css";
const initialCard = { card_number: "", expiry_month: "", expiry_year: "", cvv: "", cardholder_name: "" };
const initialAddress = { name: "", line1: "", city: "", postal_code: "", country: "US" };
export default function Checkout({ onOrderPlaced }) {
  const navigate = useNavigate();
  const [cart, setCart] = useState(null);
  const [checkout, setCheckout] = useState(null);
  const [card, setCard] = useState(initialCard);
  const [address, setAddress] = useState(initialAddress);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState(null);
  const [isFormValid, setIsFormValid] = useState(false);
  const updateField = (setter, event) => setter(current => ({ ...current, [event.target.name]: event.target.value }));
  useEffect(() => {
    let active = true;
    getCart().then(data => {
      if (!active) return;
      setCart(data);
      const saved = sessionStorage.getItem(`abc-checkout:${data.user_id}`);
      if (saved) {
        const restored = JSON.parse(saved);
        if (
          restored.user_id !== data.user_id ||
          typeof restored.checkout_id !== "string" ||
          !/^\d{5}$/.test(restored.verification_id) ||
          !Number.isFinite(restored.total_amount) ||
          !["AWAITING_PAYMENT", "PAYMENT_PENDING", "FINALIZING"].includes(restored.status)
        ) {
          throw new Error("Invalid saved checkout.");
        }
        setCheckout(restored);
      }
    })
      .catch(err => { if (active) setError(getApiError(err)); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, []);
  async function prepare() {
    setBusy(true); setError("");
    try {
      const prepared = await startCheckout();
      sessionStorage.setItem(`abc-checkout:${cart.user_id}`, JSON.stringify(prepared));
      setCheckout(prepared);
    }
    catch (err) { setError(getApiError(err)); }
    finally { setBusy(false); }
  }
  async function pay(event) {
    event.preventDefault();
    if (!checkout || busy || result?.success || !event.currentTarget.checkValidity()) return;
    setBusy(true); setError(""); setResult(null);
    try {
      const response = await processPayment({
        verification_id: checkout.verification_id,
        card: { ...card, expiry_month: Number(card.expiry_month), expiry_year: Number(card.expiry_year) },
        billing_address: address,
      });
      setResult(response);
      if (response.success && response.order_id) {
        setCard(initialCard);
        let recoveryWarning = "";
        try {
          sessionStorage.removeItem(`abc-checkout:${cart.user_id}`);
        } catch {
          recoveryWarning = "Order placed, but saved checkout recovery could not be cleared. Close this tab before starting another checkout.";
        }
        onOrderPlaced(recoveryWarning);
        navigate(`/orders/${response.order_id}`, { replace: true });
      } else if (response.payment_status === "PENDING") {
        const pending = { ...checkout, status: "PAYMENT_PENDING" };
        sessionStorage.setItem(`abc-checkout:${cart.user_id}`, JSON.stringify(pending));
        setCheckout(pending);
        setError(response.message || "Payment confirmation pending. Do not create another checkout; retry this verification ID.");
      } else if (!response.success) {
        setError(response.message || "Payment was not successful.");
      }
    } catch (err) { setError(getApiError(err)); }
    finally { setBusy(false); }
  }
  if (loading) return <Loader label="Loading checkout..." />;
  return <section className="shopping-page checkout-page">
    <h1>Checkout</h1><p className="checkout-back-link"><Link to="/cart">← Back to Cart</Link></p>
    {error && <p className="shopping-error" role="alert">{error}</p>}
    {!error && result?.message && <p role="status">{result.message}</p>}
    {!cart ? null : !cart.items.length && !checkout ? <p>Your cart is empty.</p> : <>
      <h2>Order summary</h2>
      <div className="shopping-table-wrap"><table className="shopping-table"><thead><tr><th>Product</th><th>Quantity</th><th>Subtotal</th></tr></thead>
        <tbody>{cart.items.map(item => <tr key={item.cart_item_id}><td>{item.product_name}</td><td>{item.quantity}</td><td>${Number(item.subtotal).toFixed(2)}</td></tr>)}</tbody>
      </table></div>
      <p><strong>Cart total: ${Number(cart.total_amount).toFixed(2)}</strong></p>
      {!checkout ? <button type="button" disabled={busy} onClick={prepare}>{busy ? "Preparing checkout..." : "Continue to Card Payment"}</button> : <>
        <p><strong>Checkout ID:</strong> {checkout.checkout_id}</p>
        <p><strong>Verification ID:</strong> {checkout.verification_id}</p>
        <p><strong>Payment total:</strong> {checkout.currency} {Number(checkout.total_amount).toFixed(2)}</p>
        <p><strong>Status:</strong> {checkout.status}</p>
        <p className="shopping-hint">Use simulator test card details only. Do not enter a real payment card. The FastAPI server contacts the separate payment simulator.</p>
        <form className="checkout-form" onSubmit={pay} onChange={event => setIsFormValid(event.currentTarget.checkValidity())}>
          <fieldset disabled={busy || Boolean(result?.success)}><legend>Card details (simulator)</legend>
            <label>Cardholder name<input name="cardholder_name" required maxLength="100" autoComplete="off" value={card.cardholder_name} onChange={e => updateField(setCard, e)} /></label>
            <label>Card number<input name="card_number" required inputMode="numeric" pattern="[0-9]{13,19}" minLength="13" maxLength="19" autoComplete="off" value={card.card_number} onChange={e => updateField(setCard, e)} /></label>
            <div className="checkout-fields"><label>Expiry month<input name="expiry_month" required type="number" min="1" max="12" value={card.expiry_month} onChange={e => updateField(setCard, e)} /></label>
            <label>Expiry year<input name="expiry_year" required type="number" min="2026" max="2100" value={card.expiry_year} onChange={e => updateField(setCard, e)} /></label>
            <label>CVV<input name="cvv" required type="password" inputMode="numeric" pattern="[0-9]{3}" maxLength="3" autoComplete="off" value={card.cvv} onChange={e => updateField(setCard, e)} /></label></div>
          </fieldset>
          <fieldset disabled={busy || Boolean(result?.success)}><legend>Billing address</legend>
            {[["name","Full name"],["line1","Address line 1"],["city","City"],["postal_code","Postal code"],["country","Country code (2 letters)"]].map(([key,label]) => <label key={key}>{label}<input name={key} required maxLength={key === "country" ? 2 : undefined} value={address[key]} onChange={e => updateField(setAddress, e)} /></label>)}
          </fieldset>
          <button type="submit" disabled={!isFormValid || busy || Boolean(result?.success)}>{busy ? "Processing payment..." : "Pay and Place Order"}</button>
        </form>
      </>}
    </>}
  </section>;
}
