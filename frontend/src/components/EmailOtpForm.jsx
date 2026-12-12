import { useEffect, useState } from "react";

export default function EmailOtpForm({ receipt, busy, onVerify, onResend, submitLabel = "Verify code", codeLabel = "Email verification code", showReceiptMessage = true }) {
  const [code, setCode] = useState("");
  const [remaining, setRemaining] = useState(receipt.resend_after);
  useEffect(() => {
    const timer = setInterval(() => setRemaining(value => Math.max(0, value - 1)), 1000);
    return () => clearInterval(timer);
  }, []);

  return <form className="email-otp-form" onSubmit={event => {
    event.preventDefault();
    if (!busy && /^[0-9]{6}$/.test(code)) onVerify(code);
  }}>
    {showReceiptMessage && <p role="status">{receipt.message}</p>}
    <p className="shopping-hint">The code expires in {Math.ceil(receipt.expires_in / 60)} minutes. Never share it with anyone.</p>
    <label htmlFor="email-otp">{codeLabel}</label>
    <input id="email-otp" name="otp" required inputMode="numeric" autoComplete="one-time-code"
      pattern="[0-9]{6}" maxLength="6" value={code} disabled={busy}
      onChange={event => setCode(event.target.value)} />
    <button type="submit" disabled={busy || !/^[0-9]{6}$/.test(code)}>{busy ? "Please wait..." : submitLabel}</button>
    <button type="button" className="auth-reset" disabled={busy || remaining > 0} onClick={onResend}>
      {remaining > 0 ? `Resend code in ${remaining}s` : "Resend code"}
    </button>
  </form>;
}
