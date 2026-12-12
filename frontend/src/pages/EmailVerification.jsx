import { useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import EmailOtpForm from "../components/EmailOtpForm";
import { requestEmailVerification, verifyEmail } from "../services/authService";
import { getApiError, validEmail } from "../utils/validators";

export default function EmailVerification() {
  const { state } = useLocation();
  const navigate = useNavigate();
  const [email, setEmail] = useState(state?.email || "");
  const [receipt, setReceipt] = useState(state?.receipt || null);
  const [revision, setRevision] = useState(0);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  async function send(event) {
    event?.preventDefault();
    if (busy || !validEmail(email)) return;
    setBusy(true); setError("");
    try {
      setReceipt(await requestEmailVerification(email.trim()));
      setRevision(value => value + 1);
    } catch (err) { setError(getApiError(err, "Unable to request email verification.")); }
    finally { setBusy(false); }
  }
  async function verify(code) {
    setBusy(true); setError("");
    try {
      const response = await verifyEmail(receipt.challenge_id, code);
      navigate("/login", { replace: true, state: { message: response.message } });
    } catch (err) { setError(getApiError(err)); }
    finally { setBusy(false); }
  }
  return <main className="auth-page"><section className="auth-card">
    <h2>Verify your email</h2>
    {error && <p className="error" role="alert">{error}</p>}
    {receipt ? <>
      <p>Check {email}, including your spam folder.</p>
      <EmailOtpForm key={revision} receipt={receipt} busy={busy} onVerify={verify} onResend={send} />
      <button type="button" className="auth-reset" disabled={busy} onClick={() => setReceipt(null)}>Change email</button>
    </> : <form onSubmit={send}>
      <label htmlFor="verification-email">Email</label>
      <input id="verification-email" type="email" required autoComplete="email" value={email} onChange={event => setEmail(event.target.value)} />
      <button disabled={busy || !validEmail(email)}>{busy ? "Please wait..." : "Request verification code"}</button>
    </form>}
    <p><Link to="/login">Back to login</Link></p>
  </section></main>;
}
