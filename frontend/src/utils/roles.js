import { InvalidTokenError, jwtDecode } from "jwt-decode";

export const STAFF_ROLES = ["admin", "support", "delivery_agent", "manager", "super_admin"];

export function getUserRole(token) {
    if (!token) return null;
    try {
        const claims = jwtDecode(token);
        if (!["customer", ...STAFF_ROLES].includes(claims.role) ||
            typeof claims.exp !== "number" || claims.exp * 1000 <= Date.now()) {
            return null;
        }
        return claims.role;
    } catch (error) {
        if (!(error instanceof InvalidTokenError)) throw error;
        console.warn("Unable to read the saved login token. Please log in again.");
        return null;
    }
}

export const getRoleHome = (role) => STAFF_ROLES.includes(role) ? `/${role}` : "/";
