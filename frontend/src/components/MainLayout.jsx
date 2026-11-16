import Header from "./Header";
import Navbar from "./Navbar";
import Footer from "./Footer";
import { Link } from "react-router-dom";
import { getRoleHome, STAFF_ROLES } from "../utils/roles";

function MainLayout({ children, isAuthenticated, role, onLogout, categories, search, onSearchChange, onCategoryChange }) {
  const isStaff = STAFF_ROLES.includes(role);
  return (
    <div className="app-layout">
      <Header isAuthenticated={isAuthenticated} role={role} onLogout={onLogout} />
      {isStaff ? (
        <nav className="site-navbar" aria-label="Staff navigation">
          <Link className="nav-cart" to={getRoleHome(role)}>{role === "admin" ? "Admin Dashboard" : "Support Dashboard"}</Link>
        </nav>
      ) : <Navbar categories={categories} search={search} onSearchChange={onSearchChange} onCategoryChange={onCategoryChange} isAuthenticated={isAuthenticated} />}
      <main className="main-content">{children}</main>
      <Footer role={role} />
    </div>
  );
}

export default MainLayout;
