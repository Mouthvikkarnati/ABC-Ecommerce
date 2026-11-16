import api from "./api";

export async function startCheckout() {
  return (await api.post("/api/orders/checkout", { payment_method: "Card" })).data;
}
export async function processPayment(payload) {
  return (await api.post("/api/payments/process", payload)).data;
}
