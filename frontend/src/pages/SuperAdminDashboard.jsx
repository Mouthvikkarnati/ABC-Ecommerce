import { useEffect, useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useAppContext } from "../context/AppContext";
import { changeUserRole, getUsers } from "../services/superAdminService";
import { getApiError } from "../utils/validators";
import Loader from "../components/Loader";
import "../styles/dashboard.css";

const roles = [
  ["customer", "Customer"], ["support", "Support"], ["admin", "Admin"],
  ["manager", "Manager"], ["delivery_agent", "Delivery Agent"],
];
const roleName = role => roles.find(([value]) => value === role)?.[1] || (role === "super_admin" ? "Super Admin" : role);
const pageSize = 20;

export default function SuperAdminDashboard() {
  const { user, token, setToken, isCurrentToken } = useAppContext();
  const navigate = useNavigate();
  const [page, setPage] = useState(null);
  const [draftRoles, setDraftRoles] = useState({});
  const [search, setSearch] = useState("");
  const [query, setQuery] = useState("");
  const [offset, setOffset] = useState(0);
  const [refresh, setRefresh] = useState(0);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const submitting = useRef(false);

  useEffect(() => {
    let active = true;
    getUsers({ search: query, offset, limit: pageSize }).then(data => {
      if (!active) return;
      setPage(data);
      setDraftRoles({});
    }).catch(err => {
      if (active) setError(getApiError(err, "Unable to load users."));
    }).finally(() => {
      if (active) setLoading(false);
    });
    return () => { active = false; };
  }, [query, offset, refresh]);

  function reload(nextOffset = offset, nextQuery = query) {
    setLoading(true);
    setPage(null);
    setError("");
    setMessage("");
    setOffset(nextOffset);
    setQuery(nextQuery);
    setRefresh(value => value + 1);
  }

  async function saveRole(account) {
    const role = draftRoles[account.user_id] || account.role;
    if (submitting.current || !user || role === account.role) return;
    if (!window.confirm(`Change ${account.email} from ${roleName(account.role)} to ${roleName(role)}? This signs the user out.`)) return;
    submitting.current = true;
    setBusy(true); setError(""); setMessage("");
    try {
      const updated = await changeUserRole(account.user_id, role);
      if (!isCurrentToken(token)) return;
      if (updated.user_id === user.user_id && updated.role !== "super_admin") {
        setToken(null);
        navigate("/login", { replace: true, state: { message: "Your role changed. Please log in again." } });
        return;
      }
      setPage(current => ({ ...current, items: current.items.map(item => item.user_id === updated.user_id ? updated : item) }));
      setDraftRoles(current => ({ ...current, [updated.user_id]: updated.role }));
      setMessage(`${updated.email} is now ${roleName(updated.role)}. They must log in again.`);
    } catch (err) {
      if (isCurrentToken(token)) setError(getApiError(err, "Unable to change this role."));
    } finally {
      submitting.current = false;
      setBusy(false);
    }
  }

  return <section className="staff-dashboard super-admin-dashboard">
    <div className="dashboard-heading">
      <div><h1>Super Admin</h1><p>Manage user access and work across all staff dashboards.</p></div>
      <button type="button" disabled={loading || busy} onClick={() => reload()}>Refresh users</button>
    </div>
    <div className="super-admin-workspaces">
      <Link to="/admin"><h2>Admin dashboard</h2><p>Manage products, categories, and customer orders.</p></Link>
      <Link to="/manager"><h2>Manager dashboard</h2><p>Review cancellations, returns, and manual refunds.</p></Link>
      <Link to="/delivery_agent"><h2>Delivery dashboard</h2><p>Track deliveries and update order delivery status.</p></Link>
    </div>
    <h2>User role management</h2>
    <p>New accounts are Customers. Role changes sign the affected user out. Super Admin promotion is PostgreSQL-only; the last active, verified Super Admin cannot be demoted.</p>
    <form className="dashboard-form" onSubmit={event => { event.preventDefault(); if (!busy && !loading) reload(0, search.trim()); }}>
      <label htmlFor="user-search">Find a user by name or email</label>
      <div className="dashboard-order-filter">
        <input id="user-search" type="search" maxLength="100" value={search} disabled={busy || loading} onChange={event => setSearch(event.target.value)} />
        <button type="submit" disabled={busy || loading}>Search users</button>
        <button type="button" disabled={busy || loading || (!search && !query)} onClick={() => { setSearch(""); reload(0, ""); }}>Clear</button>
      </div>
    </form>
    {error && <p className="dashboard-error" role="alert">{error}</p>}
    {message && <p className="dashboard-success" role="status">{message}</p>}
    {loading ? <Loader label="Loading users..." /> : page && <>
      <div className="dashboard-table">
        <table>
          <caption className="dashboard-sr-only">Registered users and their access roles</caption>
          <thead><tr><th>ID</th><th>Name</th><th>Email</th><th>Account status</th><th>Current role</th><th>Assign role</th></tr></thead>
          <tbody>{page.items.map(account => <tr key={account.user_id}>
            <td>{account.user_id}</td><td>{account.name}{account.user_id === user?.user_id ? " (you)" : ""}</td><td>{account.email}</td>
            <td>{!account.is_active ? "Inactive" : account.email_verified ? "Active" : "Email not verified"}</td>
            <td>{roleName(account.role)}</td>
            <td><div className="super-admin-role-control">
              <select aria-label={`Role for ${account.email}`} disabled={busy || !user}
                value={draftRoles[account.user_id] || account.role}
                onChange={event => setDraftRoles(current => ({ ...current, [account.user_id]: event.target.value }))}>
                {account.role === "super_admin" && <option value="super_admin">Super Admin</option>}
                {roles.map(([value, label]) => <option value={value} key={value}>{label}</option>)}
              </select>
              <button type="button" aria-label={`Save role for ${account.email}`}
                disabled={busy || !user || !draftRoles[account.user_id] || draftRoles[account.user_id] === account.role}
                onClick={() => saveRole(account)}>Save role</button>
            </div></td>
          </tr>)}</tbody>
        </table>
      </div>
      {!error && page.items.length === 0 && <p>No users found.</p>}
      <div className="dashboard-actions">
        <button type="button" disabled={busy || offset === 0} onClick={() => reload(Math.max(0, offset - pageSize))}>Previous</button>
        <p role="status">{page.total ? offset + 1 : 0}-{Math.min(offset + page.items.length, page.total)} of {page.total} users</p>
        <button type="button" disabled={busy || offset + pageSize >= page.total} onClick={() => reload(offset + pageSize)}>Next</button>
      </div>
    </>}
  </section>;
}
