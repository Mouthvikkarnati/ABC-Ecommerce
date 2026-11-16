import Loader from "../components/Loader";
import { useAppContext } from "../context/AppContext";
import "../styles/profile.css";

export default function Profile() {
  const { user: profile, profileError } = useAppContext();

  return (
    <section className="shopping-page profile-page">
      <h1>My Profile</h1>
      {!profile && !profileError ? <Loader label="Loading profile..." /> : profileError ? (
        <p className="shopping-error" role="alert">{profileError}</p>
      ) : profile && (
        <div className="profile-card">
          <dl className="profile-details">
            <div><dt>Name</dt><dd>{profile.name}</dd></div>
            <div><dt>Email</dt><dd>{profile.email}</dd></div>
            <div><dt>Mobile</dt><dd>{profile.mobile}</dd></div>
            <div><dt>Role</dt><dd className="profile-role">{profile.role}</dd></div>
          </dl>
        </div>
      )}
    </section>
  );
}
