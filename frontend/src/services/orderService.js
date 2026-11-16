import api from "./api";

export async function getMyOrders() {
  return (await api.get("/api/orders/me")).data;
}
