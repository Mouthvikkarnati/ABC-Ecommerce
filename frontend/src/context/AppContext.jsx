import { createContext, useCallback, useContext, useEffect, useRef, useState } from "react";
import { getCart } from "../services/cartService";
import { getMyProfile } from "../services/userService";
import { logoutUser } from "../services/authService";
import api, { refreshAccessToken, setAuthListener } from "../services/api";
import { getApiError } from "../utils/validators";
import { getUserRole, STAFF_ROLES } from "../utils/roles";

const AppContext = createContext(null);

export function AppProvider({ children }) {
  const [token, setTokenState] = useState(null);
  const [sessionId, setSessionId] = useState(0);
  const [sessionReady, setSessionReady] = useState(false);
  const [user, setUser] = useState(null);
  const [cart, setCart] = useState(null);
  const [profileError, setProfileError] = useState("");
  const tokenRef = useRef(null);
  const cartRequestRef = useRef(0);

  // Silent refresh: swap the token without clearing the signed-in user or cart.
  const applyToken = useCallback((nextToken) => {
    tokenRef.current = nextToken;
    if (nextToken) {
      api.defaults.headers.common.Authorization = `Bearer ${nextToken}`;
    } else {
      delete api.defaults.headers.common.Authorization;
    }
    setTokenState(nextToken);
  }, []);

  const setToken = useCallback((nextToken) => {
    if (tokenRef.current !== nextToken) {
      cartRequestRef.current += 1;    // Invalidate old cart requests
      setUser(null);                  // Clear old user data
      setCart(null);                  // Clear old cart
      setProfileError("");            // Clear errors
      setSessionId((id) => id + 1);   // Remount account-specific dashboards
    }
    applyToken(nextToken);
  }, [applyToken]);

  const endSession = useCallback(async () => {
    try {
      await logoutUser();
    } catch {
      // Local sign-out still proceeds if the server call fails.
    }
    setToken(null);
  }, [setToken]);

  useEffect(() => {
    setAuthListener((nextToken) => {
      if (!nextToken) {
        setToken(null);
      } else if (nextToken !== tokenRef.current) {
        applyToken(nextToken);
      }
    });
    refreshAccessToken().finally(() => setSessionReady(true));
    return () => setAuthListener(null);
  }, [applyToken, setToken]);

  const isCurrentToken = useCallback((candidate) => tokenRef.current === candidate, []);

  const refreshCart = useCallback(async () => {
    const requestToken = tokenRef.current;
    const requestId = ++cartRequestRef.current;
    const data = await getCart();
    if (tokenRef.current === requestToken && cartRequestRef.current === requestId) setCart(data);
    return data;
  }, []);

  const clearCartState = useCallback(() => {
    cartRequestRef.current += 1;
    setCart((current) => current
      ? { ...current, items: [], total_amount: 0 }
      : { items: [], total_amount: 0 });
  }, []);

  useEffect(() => {
    if (!token) return undefined;
    let active = true;
    const cartRequestId = ++cartRequestRef.current;

    getMyProfile()
      .then((profile) => {
        if (active) {
          setUser(profile);
          setProfileError("");
        }
      })
      .catch((error) => {
        if (active) setProfileError(getApiError(error, "Unable to load your name."));
      });

    if (STAFF_ROLES.includes(getUserRole(token))) {
      setCart(null);
    } else {
      getCart()
        .then((data) => {
          if (active && cartRequestRef.current === cartRequestId) setCart(data);
        })
        .catch(() => {
          if (active && cartRequestRef.current === cartRequestId) setCart(null);
        });
    }

    return () => { active = false; };
  }, [token]);

  return (
    <AppContext.Provider value={{
      token,
      setToken,
      endSession,
      sessionId,
      sessionReady,
      isCurrentToken,
      user,
      setUser,
      profileError,
      cart,
      setCart,
      refreshCart,
      clearCartState,
    }}>
      {children}
    </AppContext.Provider>
  );
}

export function useAppContext() {
  const context = useContext(AppContext);
  if (!context) throw new Error("useAppContext must be used within an AppProvider.");
  return context;
}
