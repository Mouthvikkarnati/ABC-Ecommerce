import { useEffect, useState } from "react";
import Loader from "../components/Loader";
import { getMyProfile } from "../services/userService";
import { getApiError } from "../utils/validators";
import "../styles/profile.css";

export default function Profile() {
  const [profile, setProfile] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    getMyProfile()
      .then((data) => { if (active) setProfile(data); })
      .catch((err) => {
        if (active) setError(getApiError(err, "Unable to load your profile."));
      })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, []);

  return (
    <section className="shopping-page profile-page">
      <h1>My Profile</h1>
      {loading ? <Loader label="Loading profile..." /> : error ? (
        <p className="shopping-error" role="alert">{error}</p>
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
