import { useEffect, useRef, useState } from "react";
import { Link, useNavigate,useLocation } from "react-router-dom";

import { loginUser } from "../services/authService";
import { addCartItem } from "../services/cartService";
import { getApiError, validEmail } from "../utils/validators";
import { getRoleHome, getUserRole } from "../utils/roles";
import { useAppContext } from "../context/AppContext";

function Login() {
    const navigate = useNavigate();
    const location = useLocation();
    const { setToken, isCurrentToken, refreshCart } = useAppContext();
   
    const [email, setEmail] = useState("");
    const [password, setPassword] = useState("");
    const [showPassword, setShowPassword] = useState(false);
    const [errors, setErrors] = useState("");
    const [loading, setLoading] = useState(false);
    const [welcomeMessage, setWelcomeMessage] = useState(() => location.state?.message || "");
    const submitting = useRef(false);

    // removes the one-time registration success message from navigation state,
    //  without leaving the Login page.
    useEffect(() => {
        if (!location.state?.message) return;
        const state = { ...location.state };
        delete state.message;
        navigate(`${location.pathname}${location.search}${location.hash}`, { replace: true, state });
    }, [location, navigate]);

    useEffect(() => {
        if (!welcomeMessage) return;
        const timer = setTimeout(() => setWelcomeMessage(""), 2000);
        return () => clearTimeout(timer);
    }, [welcomeMessage]);

    const isValid = validEmail(email) && password.length > 0;
    //user submit the login form
    const handleSubmit = async (event) => {
        event.preventDefault();
        if (!isValid || loading || submitting.current) return;

        //validate the pending purchase selection before logging in
        const savedItem = localStorage.getItem("pendingCartItem");
        let purchase = location.state?.pendingPurchase;
        let savedPurchase = false;
        if (!purchase && savedItem) {
            try {
                const item = JSON.parse(savedItem);
                purchase = { productId: item.product_id, quantity: item.quantity };
                savedPurchase = true;
            } catch {
                setErrors("Invalid saved cart selection. Return to the product and select it again.");
                return;
            }
        }
        if (purchase && (!Number.isInteger(purchase.productId) || purchase.productId < 1 || !Number.isInteger(purchase.quantity) || purchase.quantity < 1)) {
            setErrors("Invalid purchase selection. Return to the product and select a quantity.");
            return;
        }
        submitting.current = true;
        setWelcomeMessage("");
        setLoading(true);
        setErrors("");
        let authenticated = false;
        try {
//which page to open after login
            const data = await loginUser(email.trim(), password);
            const role = getUserRole(data.access_token);
            if (!role) throw new Error("Login returned an invalid or unsupported session.");
            authenticated = true;
            setToken(data.access_token);
            //add the pending purchase to the cart and open the cart after login
            if (purchase && role === "customer") {
                await addCartItem(purchase.productId, purchase.quantity);
                if (savedPurchase) localStorage.removeItem("pendingCartItem");
                if (!isCurrentToken(data.access_token)) return;
                if (!savedPurchase) {
                    const state = { ...location.state };
                    delete state.pendingPurchase;
                    navigate(`${location.pathname}${location.search}${location.hash}`, { replace: true, state });
                }
                try {
                    await refreshCart();
                } catch (err) {
                    if (isCurrentToken(data.access_token)) {
                        setErrors(getApiError(err, "Product added, but unable to refresh your cart."));
                    }
                    return;
                }
                if (!isCurrentToken(data.access_token)) return;
                navigate(savedPurchase ? getRoleHome(role) : "/cart", { replace: true });
            } else {
                //opens page after login according to role

                navigate(getRoleHome(role), { replace: true });
            }
        } catch (err) {
            setErrors(authenticated || err.response?.status === 403 ? getApiError(err) :
                err.response?.status === 401 ? "Invalid email or password." : getApiError(err, "Request failed. Please try again."));
        } finally {
            submitting.current = false;
            setLoading(false);
        }
    };

    return (
        <main className="auth-page">
            <form className="auth-card" onSubmit={handleSubmit}>
                <h2>Login</h2>

                {welcomeMessage && (
                    <p className="success">{welcomeMessage}</p>
                )}

                <label htmlFor="login-email">Email</label>
                <input
                    id="login-email"
                    type="email"
                    value={email}
                    onChange={(event) =>{ setEmail(event.target.value);setErrors("");}}
                    required
                />
                {email && !validEmail(email) && (
                    <small> Enter a valid email address.</small>
                )}

                <label htmlFor="login-password">Password</label>
                <div className="auth-password-field">
                    <input
                        id="login-password"
                        type={showPassword ? "text" : "password"}
                        value={password}
                        onChange={(event) =>{ setPassword(event.target.value);setErrors("");}}
                        required
                    />
                    <button
                        type="button"
                        className="auth-password-toggle"
                        aria-label={showPassword ? "Hide password" : "Show password"}
                        aria-controls="login-password"
                        aria-pressed={showPassword}
                        onClick={() => setShowPassword(value => !value)}
                        onPointerLeave={() => setShowPassword(false)}
                        onPointerCancel={() => setShowPassword(false)}
                    >
                        <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
                            <path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12Z" />
                            <circle cx="12" cy="12" r="3" />
                            {showPassword && <path d="m3 3 18 18" />}
                        </svg>
                    </button>
                </div>

                {errors && <p className="error">{errors}</p>}
                <p className="auth-help-links">
                    <Link to="/forgot-password">Forgot password?</Link>
                </p>

                <button type="submit" disabled={!isValid || loading}>
                    {loading ? "Logging in..." : "Login"}
                </button>

                <p>Don't have an account? <Link to="/register">Register</Link></p>
            </form>
        </main>
    );
}

export default Login;