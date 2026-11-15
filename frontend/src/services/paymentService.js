import api from "./api";
const auth = () => ({ headers: { Authorization: `Bearer ${localStorage.getItem("access_token") || ""}` } });
export async function startCheckout() {
  const { data } = await api.post("/api/orders/checkout", { payment_method: "Card" }, auth());
  return data;
}
export async function processPayment(payload) {
  const { data } = await api.post("/api/payments/process", payload, auth());
  return data;
}
