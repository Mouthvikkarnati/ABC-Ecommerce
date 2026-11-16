import api from "./api";

export const registerUser = async (userData) => 
    (await api.post("/api/auth/register", userData)).data;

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

export const logoutUser = () => {
    localStorage.removeItem("access_token");
};