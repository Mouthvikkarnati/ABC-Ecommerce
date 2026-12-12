import axios from "axios";

// Dev uses the Vite proxy so requests stay same-origin and the refresh cookie is sent.
const baseURL = import.meta.env.DEV ? "" : import.meta.env.VITE_API_BASE_URL;

const api = axios.create({
  baseURL,
  timeout: 15000,
  withCredentials: true,
});

const refreshClient = axios.create({
  baseURL,
  timeout: 15000,
  withCredentials: true,
});

let authListener = null;
let refreshPromise = null;

export const setAuthListener = (listener) => {
  authListener = listener;
};

// Concurrent 401s share one refresh request; the refresh token travels in an httpOnly cookie.
export const refreshAccessToken = () => {
  if (!refreshPromise) {
    refreshPromise = refreshClient.post("/api/auth/refresh")
      .then(({ data }) => {
        authListener?.(data.access_token);
        return data.access_token;
      })
      .catch(() => {
        authListener?.(null);
        return null;
      })
      .finally(() => {
        refreshPromise = null;
      });
  }
  return refreshPromise;
};

api.interceptors.response.use(
  (response) => response,
  async (error) => {
    const original = error.config;
    const isAuthEndpoint = original?.url?.includes("/api/auth/");
    if (error.response?.status !== 401 || !original || original._retried || isAuthEndpoint) {
      throw error;
    }
    original._retried = true;
    const newToken = await refreshAccessToken();
    if (!newToken) throw error;
    original.headers.Authorization = `Bearer ${newToken}`;
    return api(original);
  }
);

export default api;
