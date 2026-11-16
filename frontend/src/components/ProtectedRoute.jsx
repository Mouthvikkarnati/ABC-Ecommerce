import { Navigate, useLocation } from "react-router-dom";
import { getRoleHome } from "../utils/roles";

export default function ProtectedRoute({ isAuthenticated, role, allowedRoles = ["customer"], children }) {
  const location = useLocation();
  if (!isAuthenticated || !role) {
    return <Navigate to="/login" replace state={{ from: location.pathname }} />;
  }
  return allowedRoles.includes(role) ? children : <Navigate to={getRoleHome(role)} replace />;
}
