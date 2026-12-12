import api from "./api";

export const registerUser = async (userData) => 
    (await api.post("/api/auth/register", userData)).data;

export const requestEmailVerification = async (email) =>
    (await api.post("/api/auth/email-verification/request", { email })).data;
export const verifyEmail = async (challengeId, code) =>
    (await api.post("/api/auth/email-verification/verify", { challenge_id: challengeId, code })).data;
export const requestPasswordReset = async (email) =>
    (await api.post("/api/auth/password-reset/request", { email })).data;
export const verifyPasswordReset = async (challengeId, code) =>
    (await api.post("/api/auth/password-reset/verify", { challenge_id: challengeId, code })).data;
export const completePasswordReset = async (payload) =>
    (await api.post("/api/auth/password-reset/complete", payload)).data;

export const loginUser = async(email, password) => {
    const formData = new URLSearchParams();
    formData.append("username", email);
    formData.append("password", password);
    return (await api.post("/api/auth/login", formData, {
        headers: {
            "Content-Type": "application/x-www-form-urlencoded"
        }
    })).data;
};

export const logoutUser = async () => (await api.post("/api/auth/logout")).data;
