import {useState, useEffect,useRef} from "react";
import { Link , useNavigate } from "react-router-dom";
import {logoutUser} from "../services/authService";
import Loader from "./Loader";

function AccountMenu({ isAuthenticated, onLogout }) {
    const [open, setOpen] = useState(false);
    const [loggingOut, setLoggingOut] = useState(false);
    const navigate = useNavigate();
    const accountRef = useRef(null);

    useEffect(() => {
        if (!loggingOut) return;
        const timer = setTimeout(() => setLoggingOut(false), 800);
        return () => clearTimeout(timer);
    }, [loggingOut]);

    useEffect(() => {
        const handleClickOutside = (event) => {
            if (accountRef.current && !accountRef.current.contains(event.target)) {
                setOpen(false);
            }
        };
        document.addEventListener("pointerdown", handleClickOutside);
        return () => {
            document.removeEventListener("pointerdown", handleClickOutside);
        };
    }, []);

    const handleLogout =  () => {
        setOpen(false);
        setLoggingOut(true);
        logoutUser();
        onLogout();
        navigate("/", { replace: true });
    };

    const closeMenu = () => {
        setOpen(false);
    };

    return (
        <div className="account-menu" ref={accountRef}>
          {loggingOut ? <Loader label="Logging out..." /> : (
            <button type="button" onClick={() => setOpen(!open)} aria-expanded={open} aria-label="Account menu">
            <svg width="23" height="23" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
              <circle cx="12" cy="12" r="10"/>
              <circle cx="12" cy="9" r="3"/>
              <path d="M5.5 19c1-3 3.2-4.5 6.5-4.5s5.2 1.5 6.5 4.5"></path>
            </svg>
            <span>Account </span>
          </button>
          )}
          {open && !loggingOut && (
            <div className="account-dropdown">
              {isAuthenticated ? (
                <>
                  <Link to="/orders" onClick={closeMenu}>MyOrders</Link>
                  <button type="button" onClick={handleLogout}>Logout</button>
                </>
              ) : (
                <>
                  <Link to="/login" onClick={closeMenu}>Login</Link>
                  <Link to="/register" onClick={closeMenu}>Register</Link>
                </>
              
               )}
            </div>
          )}
        
        </div>
    );
}

export default AccountMenu;