export const validName = (name) => 
    /^[a-zA-Z ]{6,}$/.test(name.trim());

export const validEmail = (email) =>
    /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.trim());

export const validPassword = (password) =>
    password.length >= 8 &&
    /[A-Z]/.test(password) &&
    /[a-z]/.test(password) &&
    /[0-9]/.test(password) &&
    /[^A-Za-z0-9]/.test(password);

export const validMobile = (mobile) =>
    /^[6-9][0-9]{9}$/.test(mobile.trim());

export const getApiError = (error, fallback = "Request failed. Please try again.") => {
    const detail = error?.response?.data?.detail;

    if (typeof detail === "string" && detail.trim())
        return detail;

    if (Array.isArray(detail) && detail.length > 0) {
        return detail.map((item) =>
            typeof item?.msg === "string" && item.msg.trim() ? item.msg : "Invalid input"
        ).join("; ");
    }
    const message = error?.response?.data?.message;
    if (typeof message === "string" && message.trim())
        return message;
    return fallback;
};