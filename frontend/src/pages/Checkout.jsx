import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { getCart } from "../services/cartService";
import { startCheckout, processPayment, placeCodOrder, requestPaymentOtp } from "../services/paymentService";
import EmailOtpForm from "../components/EmailOtpForm";
import Loader from "../components/Loader";
import { getApiError } from "../utils/validators";
import "../styles/checkout.css";
const initialCard = { card_number: "", expiry_month: "", expiry_year: "", cvv: "", cardholder_name: "" };
const initialAddress = { name: "", line1: "", city: "", postal_code: "", country: "US" };
const upiPattern = String.raw`[A-Za-z0-9][A-Za-z0-9._\x2D]{0,255}@[A-Za-z0-9][A-Za-z0-9.\x2D]{1,63}`;
export default function Checkout({ onOrderPlaced }) {
  const navigate = useNavigate();
  const [cart, setCart] = useState(null);
  const [checkout, setCheckout] = useState(null);
  const [showPaymentDetails, setShowPaymentDetails] = useState(false);
  const [card, setCard] = useState(initialCard);
  const [upiId, setUpiId] = useState("");
  const [paymentMethod, setPaymentMethod] = useState("Card");
  const [address, setAddress] = useState(initialAddress);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState(null);
  const [isFormValid, setIsFormValid] = useState(false);
  const [otpReceipt, setOtpReceipt] = useState(null);
  const [otpRevision, setOtpRevision] = useState(0);
  const [pendingPayment, setPendingPayment] = useState(null);
  const updateField = (setter, event) => setter(current => ({ ...current, [event.target.name]: event.target.value }));
  useEffect(() => {
    let active = true;
    //load the cart and restore a saved checkout for the current user.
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
          (restored.payment_method && !["Card", "UPI"].includes(restored.payment_method)) ||
          !["AWAITING_PAYMENT", "PAYMENT_PENDING", "FINALIZING"].includes(restored.status)
        ) {
          throw new Error("Invalid saved checkout.");
        }
        setCheckout(restored);//restore the saved checkout so the user can resume payment.
        setPaymentMethod(restored.payment_method || "Card");
      }
    })
      .catch(err => { if (active) setError(getApiError(err)); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, []);

  //create a checkout and save it so the user can continue to card payment.
  async function prepare() {
    setBusy(true); setError("");
    try {
      const prepared = await startCheckout(paymentMethod);
      sessionStorage.setItem(`abc-checkout:${cart.user_id}`, JSON.stringify(prepared));
      setCheckout(prepared);
      setPaymentMethod(prepared.payment_method || "Card");
      setShowPaymentDetails(true);
      if (prepared.payment_method !== paymentMethod) {
        setError("A previous payment is still being processed. Continue with its original payment method.");
      }
    }
    catch (err) { setError(getApiError(err)); }
    finally { setBusy(false); }
  }

  async function pay(event) {
    event.preventDefault();
    if (!checkout || busy || result?.success || !event.currentTarget.checkValidity()) return;
    const payload = {
      verification_id: checkout.verification_id,
      payment_method: paymentMethod,
      ...(paymentMethod === "UPI" ? { upi_id: upiId } : {
        card: { ...card, expiry_month: Number(card.expiry_month), expiry_year: Number(card.expiry_year) },
      }),
      billing_address: address,
    };
    if (["PAYMENT_PENDING", "FINALIZING"].includes(checkout.status)) {
      await completePayment(payload);
      return;
    }
    await sendPaymentCode(payload);
  }
  async function sendPaymentCode(payload) {
    setBusy(true); setError("");
    try {
      setOtpReceipt(await requestPaymentOtp(payload));
      setPendingPayment(payload);
      setOtpRevision(value => value + 1);
    } catch (err) { setError(getApiError(err, "Unable to request a payment authorization code.")); }
    finally { setBusy(false); }
  }
  async function completePayment(payload) {
    setBusy(true); setError(""); setResult(null);
    try {
      const response = await processPayment(payload);
      setResult(response);
      if (response.success && response.order_id) {
        setCard(initialCard);
        setUpiId("");
        setPendingPayment(null); setOtpReceipt(null);
        let recoveryWarning = "";
        try {
          sessionStorage.removeItem(`abc-checkout:${cart.user_id}`);
        } catch {
          recoveryWarning = "Order placed, but saved checkout recovery could not be cleared. Close this tab before starting another checkout.";
        }
        onOrderPlaced(recoveryWarning);
        navigate(`/orders/${response.order_id}`, { replace: true });
      } else if (response.payment_status === "PENDING") {
        setOtpReceipt(null); setPendingPayment(null);
        const pending = { ...checkout, status: "PAYMENT_PENDING" };
        sessionStorage.setItem(`abc-checkout:${cart.user_id}`, JSON.stringify(pending));
        setCheckout(pending);
        setError(response.message || "Payment confirmation pending. Do not create another checkout; retry this verification ID.");
      } else if (!response.success) {
        setOtpReceipt(null); setPendingPayment(null);
        const retryable = { ...checkout, status: "AWAITING_PAYMENT" };
        sessionStorage.setItem(`abc-checkout:${cart.user_id}`, JSON.stringify(retryable));
        setCheckout(retryable);
        setError(response.message || "Payment was not successful.");
      }
    } catch (err) { setError(getApiError(err)); }
    finally { setBusy(false); }
  }
  async function placeCod(event) {
    event.preventDefault();
    if (busy || !event.currentTarget.checkValidity()) return;
    setBusy(true); setError("");
    try {
      const keyName = `abc-cod:${cart.user_id}`;
      let key = sessionStorage.getItem(keyName);
      if (!key) {
        key = crypto.randomUUID();
        sessionStorage.setItem(keyName, key);
      }
      const response = await placeCodOrder(key, address);
      let message = "COD order placed. Payment is due on delivery.";
      try {
        sessionStorage.removeItem(keyName);
        sessionStorage.removeItem(`abc-checkout:${cart.user_id}`);
      } catch {
        message = "COD order placed, but saved checkout recovery could not be cleared. Close this tab before starting another checkout.";
      }
      onOrderPlaced(message);
      navigate(`/orders/${response.order_id}`, { replace: true });
    } catch (err) { setError(getApiError(err, "Unable to place COD order.")); }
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
    {/* show order summary */}
        <tbody>{cart.items.map(item => <tr key={item.cart_item_id}><td>{item.product_name}</td><td>{item.quantity}</td><td>${Number(item.subtotal).toFixed(2)}</td></tr>)}</tbody>
      </table></div>
      <p><strong>Cart total: ${Number(cart.total_amount).toFixed(2)}</strong></p>
      {!showPaymentDetails ? <>
        <label>Payment method <select value={paymentMethod} onChange={event => setPaymentMethod(event.target.value)} disabled={busy || ["PAYMENT_PENDING", "FINALIZING"].includes(checkout?.status)}>
          <option value="Card">Card</option><option value="COD">Cash on delivery</option><option value="UPI">UPI</option>
        </select></label>
        {["PAYMENT_PENDING", "FINALIZING"].includes(checkout?.status) && <p className="shopping-hint">A payment is still being processed. Continue with the original payment method to recover it.</p>}
        {paymentMethod === "COD" ? <form className="checkout-form" onSubmit={placeCod}>
          <fieldset disabled={busy}><legend>Delivery address</legend>
            {[["name","Full name"],["line1","Address line 1"],["city","City"],["postal_code","Postal code"],["country","Country code (2 letters)"]].map(([key,label]) => <label key={key}>{label}<input name={key} required maxLength={key === "country" ? 2 : undefined} value={address[key]} onChange={e => updateField(setAddress, e)} /></label>)}
          </fieldset><button type="submit" disabled={busy}>{busy ? "Placing order..." : "Place COD order"}</button>
        </form> : <button type="button" disabled={busy} onClick={prepare}>{busy ? "Preparing checkout..." : `Continue to ${paymentMethod} Payment`}</button>}
      </> : <>
        <p><strong>Checkout ID:</strong> {checkout.checkout_id}</p>
        <p><strong>Verification ID:</strong> {checkout.verification_id}</p>
        <p><strong>Payment total:</strong> {checkout.currency} {Number(checkout.total_amount).toFixed(2)}</p>
        <p><strong>Status:</strong> {checkout.status}</p>
        <p className="shopping-hint">Test payments only: use a fictional UPI ID or simulator card details. No real payment is made.</p>
        {otpReceipt ? <section className="checkout-otp">
          <h2>Payment authorization</h2>
          <p>Authorize payment of {checkout.currency} {Number(checkout.total_amount).toFixed(2)} using the OTP sent to your account email. Payment is processed only after this code is validated.</p>
          <EmailOtpForm key={otpRevision} receipt={otpReceipt} busy={busy} showReceiptMessage={false}
            onVerify={code => completePayment({ ...pendingPayment, otp_challenge_id: otpReceipt.challenge_id, otp_code: code })}
            onResend={() => sendPaymentCode(pendingPayment)} codeLabel="Payment OTP" submitLabel="Authorize and pay" />
          <button type="button" disabled={busy} onClick={() => { setOtpReceipt(null); setPendingPayment(null); }}>Edit payment details</button>
        </section> : <form className="checkout-form" onSubmit={pay} onChange={event => setIsFormValid(event.currentTarget.checkValidity())}>
          {paymentMethod === "UPI" ? <fieldset disabled={busy || Boolean(result?.success)}><legend>UPI details (simulator)</legend>
            <label>UPI ID<input name="upi_id" required maxLength="321" pattern={upiPattern} placeholder="test@bank" autoComplete="off" value={upiId} onChange={event => setUpiId(event.target.value)} /></label>
          </fieldset> : <fieldset disabled={busy || Boolean(result?.success)}><legend>Card details (simulator)</legend>
            <label>Cardholder name<input name="cardholder_name" required maxLength="100" autoComplete="off" value={card.cardholder_name} onChange={e => updateField(setCard, e)} /></label>
            <label>Card number<input name="card_number" required inputMode="numeric" pattern="[0-9]{13,19}" minLength="13" maxLength="19" autoComplete="off" value={card.card_number} onChange={e => updateField(setCard, e)} /></label>
            <div className="checkout-fields"><label>Expiry month<input name="expiry_month" required type="number" min="1" max="12" value={card.expiry_month} onChange={e => updateField(setCard, e)} /></label>
            <label>Expiry year<input name="expiry_year" required type="number" min="2026" max="2100" value={card.expiry_year} onChange={e => updateField(setCard, e)} /></label>
            <label>CVV<input name="cvv" required type="password" inputMode="numeric" pattern="[0-9]{3}" maxLength="3" autoComplete="off" value={card.cvv} onChange={e => updateField(setCard, e)} /></label></div>
          </fieldset>}
          <fieldset disabled={busy || Boolean(result?.success)}><legend>Billing address</legend>
            {[["name","Full name"],["line1","Address line 1"],["city","City"],["postal_code","Postal code"],["country","Country code (2 letters)"]].map(([key,label]) => <label key={key}>{label}<input name={key} required maxLength={key === "country" ? 2 : undefined} value={address[key]} onChange={e => updateField(setAddress, e)} /></label>)}
          </fieldset>
          <button type="submit" disabled={!isFormValid || busy || Boolean(result?.success)}>{busy ? "Please wait..." : ["PAYMENT_PENDING", "FINALIZING"].includes(checkout.status) ? "Retry payment confirmation" : "Continue to payment authorization"}</button>
        </form>}
      </>}
    </>}
  </section>;
}
