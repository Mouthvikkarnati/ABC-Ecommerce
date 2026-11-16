import api from "./api";

export const getMyProfile = async () => (await api.get("/api/users/me")).data;
