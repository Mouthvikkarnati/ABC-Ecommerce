import api from "./api";

const auth = () => ({ headers: { Authorization: `Bearer ${localStorage.getItem("access_token") || ""}` } });

export async function getCart() {
  const { data } = await api.get("/api/cart", auth());
  return data;
}
export async function addCartItem(productId, quantity = 1) {
  const { data } = await api.post("/api/cart/items", { items: [{ product_id: productId, quantity }] }, auth());
  return data;
}
export async function updateCartItem(productId, quantity) {
  const { data } = await api.put(`/api/cart/items/${productId}`, { quantity }, auth());
  return data;
}
export async function removeCartItem(productId) {
  const { data } = await api.delete(`/api/cart/items/${productId}`, auth());
  return data;
}
export async function clearCart() {
  const { data } = await api.delete("/api/cart", auth());
  return data;
}
