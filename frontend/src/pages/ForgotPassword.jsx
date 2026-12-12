import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import EmailOtpForm from "../components/EmailOtpForm";
import { completePasswordReset, requestPasswordReset, verifyPasswordReset } from "../services/authService";
import { getApiError, validEmail, validPassword } from "../utils/validators";

export default function ForgotPassword() {
  const navigate = useNavigate();
  const [email, setEmail] = useState("");
  const [receipt, setReceipt] = useState(null);
  const [revision, setRevision] = useState(0);
  const [resetToken, setResetToken] = useState("");
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  async function send(event) {
    event?.preventDefault();
    if (busy || !validEmail(email)) return;
    setBusy(true); setError("");
    try {
      setReceipt(await requestPasswordReset(email.trim()));
      setRevision(value => value + 1);
    } catch (err) { setError(getApiError(err, "Unable to request password recovery.")); }
    finally { setBusy(false); }
  }
  async function verify(code) {
    setBusy(true); setError("");
    try {
      const response = await verifyPasswordReset(receipt.challenge_id, code);
      setResetToken(response.reset_token);
    } catch (err) { setError(getApiError(err)); }
    finally { setBusy(false); }
  }
  async function reset(event) {
    event.preventDefault();
    if (busy || !validPassword(password) || password.length > 128 || password !== confirm) return;
    setBusy(true); setError("");
    try {
      const response = await completePasswordReset({
        challenge_id: receipt.challenge_id, reset_token: resetToken,
        new_password: password, confirm_password: confirm,
      });
      setPassword(""); setConfirm(""); setResetToken("");
      navigate("/login", { replace: true, state: { message: response.message } });
    } catch (err) { setError(getApiError(err)); }
    finally { setBusy(false); }
  }
  return <main className="auth-page"><section className="auth-card">
    <h2>{resetToken ? "Create new password" : "Forgot password"}</h2>
    {error && <p className="error" role="alert">{error}</p>}
    {resetToken ? <form onSubmit={reset}>
      <p>Use at least 8 characters with uppercase, lowercase, a number, and a special character.</p>
      <label htmlFor="new-password">New password</label>
      <input id="new-password" type="password" autoComplete="new-password" required minLength="8" maxLength="128" value={password} onChange={event => setPassword(event.target.value)} />
      <label htmlFor="confirm-password">Confirm new password</label>
      <input id="confirm-password" type="password" autoComplete="new-password" required maxLength="128" value={confirm} onChange={event => setConfirm(event.target.value)} />
      {confirm && password !== confirm && <small>Passwords do not match.</small>}
      <button disabled={busy || !validPassword(password) || password !== confirm}>{busy ? "Saving..." : "Save new password"}</button>
      <button type="button" className="auth-reset" disabled={busy} onClick={() => { setResetToken(""); setReceipt(null); setPassword(""); setConfirm(""); }}>Start again</button>
    </form> : receipt ? <>
      <p>Check {email}, including your spam folder.</p>
      <EmailOtpForm key={revision} receipt={receipt} busy={busy} onVerify={verify} onResend={send} />
      <button type="button" className="auth-reset" disabled={busy} onClick={() => setReceipt(null)}>Change email</button>
    </> : <form onSubmit={send}>
      <p>Request a code to verify ownership of your account email.</p>
      <label htmlFor="reset-email">Email</label>
      <input id="reset-email" type="email" autoComplete="email" required value={email} onChange={event => setEmail(event.target.value)} />
      <button disabled={busy || !validEmail(email)}>{busy ? "Please wait..." : "Request reset code"}</button>
    </form>}
    <p><Link to="/login">Back to login</Link></p>
  </section></main>;
}
