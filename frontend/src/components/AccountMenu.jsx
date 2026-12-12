import {startTransition, useState, useEffect, useRef} from "react";
import { Link , useNavigate } from "react-router-dom";
import { getRoleHome, STAFF_ROLES } from "../utils/roles";

function AccountMenu({ isAuthenticated, role, onLogout }) {
    const [open, setOpen] = useState(false);
    const navigate = useNavigate();
    const accountRef = useRef(null);

    useEffect(() => {
        const handleClickOutside = (event) => {
            if (accountRef.current && !accountRef.current.contains(event.target)) {
                setOpen(false);
            }
        };
        document.addEventListener("pointerdown", handleClickOutside);
        return () => {
          //removes the listener when the component is removed, to avoid leaving it active.
            document.removeEventListener("pointerdown", handleClickOutside);
        };
    }, []);

    const handleLogout =  () => {
        setOpen(false);
        startTransition(() => {
            onLogout();
            navigate("/", { replace: true });
        });
    };

    const closeMenu = () => {
        setOpen(false);
    };

    return (
        <div className="account-menu" ref={accountRef}>
            <button type="button" onClick={() => setOpen(!open)} aria-expanded={open} aria-label="Account menu">
            <svg width="23" height="23" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
              <circle cx="12" cy="12" r="10"/>
              <circle cx="12" cy="9" r="3"/>
              <path d="M5.5 19c1-3 3.2-4.5 6.5-4.5s5.2 1.5 6.5 4.5"></path>
            </svg>
            <span>Account </span>
          </button>
          {open && (
            <div className="account-dropdown">
              {isAuthenticated ? (
                <>
                  <Link to="/profile" onClick={closeMenu}>My Profile</Link>
                  {STAFF_ROLES.includes(role) ? (
                    <Link to={getRoleHome(role)} onClick={closeMenu}>Dashboard</Link>
                  ) : <Link to="/orders" onClick={closeMenu}>MyOrders</Link>}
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