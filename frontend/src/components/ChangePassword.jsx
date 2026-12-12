import { useState } from "react";
import EmailOtpForm from "./EmailOtpForm";
import { requestPasswordChange, verifyPasswordChange } from "../services/userService";
import { getApiError, validPassword } from "../utils/validators";

const emptyForm = { current: "", password: "", confirm: "" };
const emptyVisible = { current: false, password: false, confirm: false };

function passwordStrength(password) {
  if (!password) return null;
  const score = [
    password.length >= 8,
    /[A-Z]/.test(password),
    /[a-z]/.test(password),
    /\d/.test(password),
    /[^A-Za-z0-9]/.test(password),
  ].filter(Boolean).length;
  if (score <= 2) return { label: "Weak", color: "#dc2626", width: "33%" };
  if (score <= 4) return { label: "Medium", color: "#d97706", width: "66%" };
  return { label: "Strong", color: "#15803d", width: "100%" };
}

function PasswordField({ id, name, label, value, onChange, visible, onToggle, autoComplete, minLength }) {
  return <>
    <label htmlFor={id}>{label}</label>
    <div className="password-field">
      <input id={id} name={name} type={visible ? "text" : "password"} autoComplete={autoComplete} required
        minLength={minLength} maxLength="128" value={value} onChange={onChange} />
      <button type="button" className="password-toggle" onClick={onToggle} aria-pressed={visible}
        aria-label={`${visible ? "Hide" : "Show"} ${label.toLowerCase()}`}>
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
          <path d="M1 12s4-7 11-7 11 7 11 7-4 7-11 7-11-7-11-7z" />
          <circle cx="12" cy="12" r="3" />
          {visible && <path d="M3 3l18 18" />}
        </svg>
      </button>
    </div>
  </>;
}

export default function ChangePassword({ onSuccess }) {
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState(emptyForm);
  const [visible, setVisible] = useState(emptyVisible);
  const [receipt, setReceipt] = useState(null);
  const [revision, setRevision] = useState(0);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const canSubmit = !busy && form.current && validPassword(form.password) && form.password === form.confirm;
  const strength = passwordStrength(form.password);

  function update(event) {
    setForm(value => ({ ...value, [event.target.name]: event.target.value }));
  }

  function toggle(field) {
    setVisible(value => ({ ...value, [field]: !value[field] }));
  }

  function reset() {
    setOpen(false); setForm(emptyForm); setVisible(emptyVisible); setReceipt(null); setError("");
  }

  async function send(event) {
    event?.preventDefault();
    if (!canSubmit) return;
    setBusy(true); setError(""); setSuccess("");
    try {
      setReceipt(await requestPasswordChange({
        current_password: form.current, new_password: form.password, confirm_password: form.confirm,
      }));
      setRevision(value => value + 1);
    } catch (err) { setError(getApiError(err, "Unable to start the password change.")); }
    finally { setBusy(false); }
  }

  async function verify(code) {
    setBusy(true); setError("");
    try {
      const response = await verifyPasswordChange(receipt.challenge_id, code);
      reset();
      setSuccess(response.message);
      onSuccess?.(response.message);
    } catch (err) { setError(getApiError(err)); }
    finally { setBusy(false); }
  }

  if (!open) {
    return <div className="password-change">
      <h2>Password</h2>
      <p>Change your password regularly to keep your account secure. We'll email you a code to confirm the change.</p>
      {success && <div className="password-success" role="status">
        <span className="password-success-icon" aria-hidden="true">✓</span>
        <div><strong>{success}</strong><p>A confirmation email has been sent to your inbox.</p></div>
      </div>}
      <button type="button" className="password-change-button" onClick={() => { setOpen(true); setSuccess(""); }}>Change password</button>
    </div>;
  }

  return <div className="password-change">
    <h2>Change password</h2>
    {error && <p className="shopping-error" role="alert">{error}</p>}
    {receipt ? <>
      <p>We emailed a code to confirm the change. Your password changes only after you enter it.</p>
      <EmailOtpForm key={revision} receipt={receipt} busy={busy} onVerify={verify} onResend={send}
        submitLabel="Confirm password change" codeLabel="Email verification code" />
      <button type="button" disabled={busy} onClick={reset}>Cancel</button>
    </> : <form onSubmit={send}>
      <PasswordField id="current-password" name="current" label="Current password" value={form.current} onChange={update}
        visible={visible.current} onToggle={() => toggle("current")} autoComplete="current-password" />
      <PasswordField id="new-password" name="password" label="New password" value={form.password} onChange={update}
        visible={visible.password} onToggle={() => toggle("password")} autoComplete="new-password" minLength={8} />
      {strength && <div className="password-strength" aria-live="polite">
        <div className="password-strength-bar"><span style={{ width: strength.width, background: strength.color }} /></div>
        <small style={{ color: strength.color }}>Strength: {strength.label}</small>
      </div>}
      <small>Use at least 8 characters with uppercase, lowercase, a number, and a special character.</small>
      <PasswordField id="confirm-new-password" name="confirm" label="Confirm new password" value={form.confirm} onChange={update}
        visible={visible.confirm} onToggle={() => toggle("confirm")} autoComplete="new-password" />
      {form.confirm && form.password !== form.confirm && <small>Passwords do not match.</small>}
      <button disabled={!canSubmit}>{busy ? "Please wait..." : "Send code"}</button>
      <button type="button" disabled={busy} onClick={reset}>Cancel</button>
    </form>}
  </div>;
}
