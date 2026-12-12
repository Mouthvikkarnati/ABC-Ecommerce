import api from "./api";

// The simulator call retries up to three times with 5s timeouts, so the global 15s limit can cut off a payment that is still being processed.
const PAYMENT_TIMEOUT_MS = 45000;

export async function startCheckout(paymentMethod = "Card") {
  return (await api.post("/api/orders/checkout", { payment_method: paymentMethod })).data;
}
export async function processPayment(payload) {
  return (await api.post("/api/payments/process", payload, { timeout: PAYMENT_TIMEOUT_MS })).data;
}
export async function requestPaymentOtp(payload) {
  return (await api.post("/api/payments/otp/request", payload, { timeout: PAYMENT_TIMEOUT_MS })).data;
}
export async function placeCodOrder(idempotencyKey, address) {
  return (await api.post("/api/orders/cod", { idempotency_key: idempotencyKey, address })).data;
}
