import api from "./api";
const auth = () => ({ headers: { Authorization: `Bearer ${localStorage.getItem("access_token") || ""}` } });

export async function getMyOrders() {
  const { data } = await api.get("/api/orders/me", auth());
  return data;
}
export async function getOrderDetails(userId, orderId) {
  const { data } = await api.get(`/api/orders/${userId}/${orderId}`, auth());
  return data;
}
