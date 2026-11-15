import { Link } from "react-router-dom";
import AccountMenu from "./AccountMenu";

function Header({ isAuthenticated , onLogout }) {
    return (
        <header className="site-header">
            
                <Link to="/" className="site-logo">ABC Online Shopping</Link>
                
                <AccountMenu isAuthenticated={isAuthenticated} onLogout={onLogout} />
            
                
        </header>
    );
}

export default Header;