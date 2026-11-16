import api from "./api";

export const getProducts = async () => (await api.get("/api/products")).data;
export const getProduct = async (productId) =>
    (await api.get(`/api/products/${encodeURIComponent(productId)}`)).data;

