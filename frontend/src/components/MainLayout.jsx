import Header from "./Header";
import Navbar from "./Navbar";
import Footer from "./Footer";
import { Link, NavLink } from "react-router-dom";
import { getRoleHome, STAFF_ROLES } from "../utils/roles";

function MainLayout({ children, isAuthenticated, role, onLogout, categories, search, onSearchChange, onCategoryChange }) {
  const isStaff = STAFF_ROLES.includes(role);
  const dashboardName = {
    admin: "Admin Dashboard",
    support: "Support Dashboard",
    delivery_agent: "Delivery Dashboard",
    manager: "Manager Dashboard",
    super_admin: "Super Admin Dashboard",
  }[role];
  return (
    <div className="app-layout">
      <Header isAuthenticated={isAuthenticated} role={role} onLogout={onLogout} />
      {isStaff ? (
        <nav className={`site-navbar${role === "super_admin" ? " super-admin-nav" : ""}`} aria-label="Staff navigation">
          {role === "super_admin" ? <>
            <NavLink className="nav-cart" to="/super_admin">User management</NavLink>
            <NavLink className="nav-cart" to="/admin">Admin dashboard</NavLink>
            <NavLink className="nav-cart" to="/manager">Manager dashboard</NavLink>
            <NavLink className="nav-cart" to="/delivery_agent">Delivery dashboard</NavLink>
          </> : <Link className="nav-cart" to={getRoleHome(role)}>{dashboardName}</Link>}
        </nav>
      ) : <Navbar categories={categories} search={search} onSearchChange={onSearchChange} onCategoryChange={onCategoryChange} isAuthenticated={isAuthenticated} />}
      <main className="main-content">{children}</main>
      <Footer role={role} />
    </div>
  );
}

export default MainLayout;
