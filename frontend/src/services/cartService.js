import api from "./api";

export async function getCart() {
  return (await api.get("/api/cart")).data;
}
export async function addCartItem(productId, quantity = 1) {
  return (await api.post("/api/cart/items", { items: [{ product_id: productId, quantity }] })).data;
}
export async function updateCartItem(productId, quantity) {
  return (await api.put(`/api/cart/items/${productId}`, { quantity })).data;
}
export async function removeCartItem(productId) {
  return (await api.delete(`/api/cart/items/${productId}`)).data;
}
export async function clearCart() {
  return (await api.delete("/api/cart")).data;
}
