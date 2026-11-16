import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { getMyProfile } from "../services/userService";
import { getApiError } from "../utils/validators";
import AccountMenu from "./AccountMenu";

function Header({ isAuthenticated, role, onLogout }) {
    const [profileResult, setProfileResult] = useState(null);
    const token = localStorage.getItem("access_token");

    useEffect(() => {
        if (!isAuthenticated || !token) return;

        let active = true;
        getMyProfile()
            .then((profile) => { if (active) setProfileResult({ token, name: profile.name }); })
            .catch((error) => {
                if (active) setProfileResult({ token, error: getApiError(error, "Unable to load your name.") });
            });
        return () => { active = false; };
    }, [isAuthenticated, token]);

    const currentProfile = profileResult?.token === token ? profileResult : null;

    return (
        <header className="site-header">
            <Link to="/" className="site-logo">ABC Online Shopping</Link>
            <div className="header-account">
                <span className="header-welcome">
                    {isAuthenticated ? `Welcome${currentProfile?.name ? `, ${currentProfile.name}` : ""}` : "Welcome, Guest"}
                </span>
                {currentProfile?.error && <span className="header-profile-error" role="status">{currentProfile.error}</span>}
                <AccountMenu isAuthenticated={isAuthenticated} role={role} onLogout={onLogout} />
            </div>
        </header>
    );
}

export default Header;