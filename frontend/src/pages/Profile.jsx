import ChangePassword from "../components/ChangePassword";
import Loader from "../components/Loader";
import { useAppContext } from "../context/AppContext";
import { getMyOrders } from "../services/orderService";
import { updateMyProfile } from "../services/userService";
import { getApiError, validMobile, validName } from "../utils/validators";
import { Link } from "react-router-dom";
import { useEffect, useState } from "react";
import "../styles/profile.css";

const SECTIONS = [
  { id: "profile", label: "Profile details" },
  { id: "security", label: "Security" },
  { id: "orders", label: "My orders", to: "/orders" },
  { id: "addresses", label: "Addresses", soon: true },
  { id: "wishlist", label: "Wishlist", soon: true },
];

function initials(name = "") {
  return name.trim().split(/\s+/).slice(0, 2).map(part => part[0]).join("").toUpperCase() || "?";
}

export default function Profile() {
  const { user: profile, setUser, profileError, cart } = useAppContext();
  const [section, setSection] = useState("profile");
  const [editing, setEditing] = useState(false);
  const [form, setForm] = useState({ name: "", mobile: "" });
  const [saving, setSaving] = useState(false);
  const [formError, setFormError] = useState("");
  const [orderCount, setOrderCount] = useState(null);
  const [toast, setToast] = useState("");
  const cartCount = Array.isArray(cart?.items)
    ? cart.items.reduce((total, item) => total + Number(item.quantity || 0), 0)
    : 0;

  useEffect(() => {
    let active = true;
    getMyOrders()
      .then(orders => { if (active) setOrderCount(Array.isArray(orders) ? orders.length : null); })
      .catch(() => { if (active) setOrderCount(null); });
    return () => { active = false; };
  }, []);

  useEffect(() => {
    if (!toast) return;
    const timer = setTimeout(() => setToast(""), 3000);
    return () => clearTimeout(timer);
  }, [toast]);

  function startEdit() {
    setForm({ name: profile.name, mobile: profile.mobile });
    setFormError("");
    setEditing(true);
  }

  async function saveProfile(event) {
    event.preventDefault();
    if (!validName(form.name)) return setFormError("Name must be at least 6 letters (letters and spaces only).");
    if (!validMobile(form.mobile)) return setFormError("Enter a valid 10-digit mobile number.");
    setSaving(true);
    setFormError("");
    try {
      setUser(await updateMyProfile({ name: form.name.trim(), mobile: form.mobile.trim() }));
      setEditing(false);
      setToast("Profile updated.");
    } catch (err) {
      setFormError(getApiError(err, "Unable to update profile."));
    } finally {
      setSaving(false);
    }
  }

  return (
    <section className="shopping-page profile-page">
      <nav className="profile-breadcrumbs" aria-label="Breadcrumb">
        <Link to="/">Home</Link><span>/</span><span>Account</span><span>/</span><span aria-current="page">Profile</span>
      </nav>
      <h1>My Profile</h1>
      {toast && <div className="profile-toast" role="status">{toast}</div>}
      {!profile && !profileError ? <Loader label="Loading profile..." /> : profileError ? (
        <p className="shopping-error" role="alert">{profileError}</p>
      ) : profile && <>
        <div className="profile-hero">
          <div className="profile-avatar" aria-hidden="true">{initials(profile.name)}</div>
          <div className="profile-hero-text">
            <h2>{profile.name}</h2>
            <p>{profile.email}</p>
          </div>
          {!editing && <button type="button" className="profile-edit-button" onClick={startEdit}>Edit profile</button>}
        </div>
        <div className="profile-stats">
          <div className="profile-stat"><span>Orders</span><strong>{orderCount ?? "—"}</strong></div>
          <div className="profile-stat"><span>Items in cart</span><strong>{cartCount}</strong></div>
          <div className="profile-stat"><span>Account type</span><strong className="profile-role">{profile.role}</strong></div>
        </div>
        <div className="profile-layout">
          <nav className="profile-nav" aria-label="Account sections">
            {SECTIONS.map(item => {
              if (item.to) return <Link key={item.id} to={item.to} className="profile-nav-item">{item.label}</Link>;
              if (item.soon) return <span key={item.id} className="profile-nav-item is-disabled" aria-disabled="true">{item.label} <small>Coming soon</small></span>;
              return <button key={item.id} type="button" className={`profile-nav-item${section === item.id ? " is-active" : ""}`}
                aria-current={section === item.id ? "page" : undefined} onClick={() => setSection(item.id)}>{item.label}</button>;
            })}
          </nav>
          <div className="profile-content">
            {section === "profile" && (editing ? (
              <form className="profile-card profile-edit" onSubmit={saveProfile}>
                <label htmlFor="profile-name">Name</label>
                <input id="profile-name" value={form.name} maxLength={100} required
                  onChange={event => setForm({ ...form, name: event.target.value })} />
                <label htmlFor="profile-mobile">Mobile</label>
                <input id="profile-mobile" inputMode="numeric" value={form.mobile} maxLength={10} required
                  onChange={event => setForm({ ...form, mobile: event.target.value })} />
                {formError && <p className="shopping-error" role="alert">{formError}</p>}
                <div className="profile-edit-actions">
                  <button disabled={saving}>{saving ? "Saving..." : "Save changes"}</button>
                  <button type="button" disabled={saving} onClick={() => setEditing(false)}>Cancel</button>
                </div>
              </form>
            ) : (
              <div className="profile-card">
                <dl className="profile-details">
                  <div><dt>Name</dt><dd>{profile.name}</dd></div>
                  <div><dt>Email</dt><dd>{profile.email}</dd></div>
                  <div><dt>Mobile</dt><dd>{profile.mobile}</dd></div>
                </dl>
              </div>
            ))}
            {section === "security" && <div className="profile-card"><ChangePassword onSuccess={setToast} /></div>}
          </div>
        </div>
      </>}
    </section>
  );
}
