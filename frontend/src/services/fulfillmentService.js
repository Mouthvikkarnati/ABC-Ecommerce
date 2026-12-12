import api from "./api";

export async function cancelOrder(id) {
  return (await api.post(`/api/orders/${id}/cancel`)).data;
}
export async function requestReturn(id) {
  return (await api.post(`/api/orders/${id}/return`)).data;
}
export async function getDeliveryOrders(params) {
  return (await api.get("/api/delivery/orders", { params })).data;
}
export async function updateDelivery(id, status) {
  return (await api.patch(`/api/delivery/orders/${id}/status`, { status })).data;
}
export async function getReviewOrders() {
  return (await api.get("/api/manager/orders")).data;
}
export async function getDecisions(id) {
  return (await api.get(`/api/manager/orders/${id}/decisions`)).data;
}
export async function decide(id, action, reason) {
  return (await api.post(`/api/manager/orders/${id}/decisions`, { action, reason })).data;
}
