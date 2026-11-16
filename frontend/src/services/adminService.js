import api from "./api";

export const getAllOrders = async () => (await api.get("/api/admin/orders")).data;
export const createProduct = async (data) => (await api.post("/api/admin/products", data)).data;
export const updateProduct = async (id, data) =>
    (await api.put(`/api/admin/products/${encodeURIComponent(id)}`, data)).data;
export const deactivateProduct = async (id) =>
    (await api.delete(`/api/admin/products/${encodeURIComponent(id)}`)).data;
export const createCategory = async (data) => (await api.post("/api/admin/categories", data)).data;
export const updateCategory = async (id, data) =>
    (await api.put(`/api/admin/categories/${encodeURIComponent(id)}`, data)).data;
export const deleteCategory = async (id) =>
    (await api.delete(`/api/admin/categories/${encodeURIComponent(id)}`)).data;
