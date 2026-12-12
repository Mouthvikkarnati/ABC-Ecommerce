import api from "./api";

export const getUsers = async (params) =>
    (await api.get("/api/super-admin/users", { params })).data;

export const changeUserRole = async (userId, role) =>
    (await api.patch(`/api/super-admin/users/${encodeURIComponent(userId)}/role`, { role })).data;
