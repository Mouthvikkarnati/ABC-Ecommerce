import api from "./api";

export const getMyProfile = async () => (await api.get("/api/users/me")).data;
export const updateMyProfile = async (payload) => (await api.put("/api/users/me", payload)).data;
export const requestPasswordChange = async (payload) =>
    (await api.post("/api/users/me/password/request", payload)).data;
export const verifyPasswordChange = async (challengeId, code) =>
    (await api.post("/api/users/me/password/verify", { challenge_id: challengeId, code })).data;
