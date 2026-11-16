import { Link } from "react-router-dom";
import AccountMenu from "./AccountMenu";
import { useAppContext } from "../context/AppContext";

function Header({ isAuthenticated, role, onLogout }) {
    const { user, profileError } = useAppContext();

    return (
        <header className="site-header">
            <Link to="/" className="site-logo">ABC Online Shopping</Link>
            <div className="header-account">
                <span className="header-welcome">
                    {isAuthenticated ? `Welcome${user?.name ? `, ${user.name}` : ""}` : "Welcome, Guest"}
                </span>
                {profileError && <span className="header-profile-error" role="status">{profileError}</span>}
                <AccountMenu isAuthenticated={isAuthenticated} role={role} onLogout={onLogout} />
            </div>
        </header>
    );
}

export default Header;