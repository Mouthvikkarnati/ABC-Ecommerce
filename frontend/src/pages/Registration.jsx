import {useState} from "react";
import {Link, useNavigate} from "react-router-dom";
import {registerUser} from "../services/authService";
import {validName, validEmail, validPassword, validMobile,getApiError} from "../utils/validators";

const initialForm = { name: "", email: "", mobile: "", password: "" };

function Register() {
    const navigate = useNavigate();
    const [form, setForm] = useState(initialForm);
    const [error, setError] = useState("");
    const [loading, setLoading] = useState(false);

    const isValid = 
      validName(form.name) &&
      validEmail(form.email) &&
      validMobile(form.mobile) &&
      validPassword(form.password);

    const handleChange = (event) => {
        const {name, value} = event.target;
        setForm((previous) => ({
            ...previous,
            [name]: value
        }));

        setError("");
        
    };

    const handleReset = () => {
        setForm(initialForm);
        setError("");
    };

    const handleSubmit = async (event) => {
        event.preventDefault();
        if (!isValid || loading) return;
        setLoading(true);
        setError("");
        try {
            const receipt = await registerUser({
              ...form,
            name: form.name.trim(),
            email: form.email.trim(),
            });
            setForm(initialForm);
            navigate("/verify-email", { state: { email: form.email.trim(), receipt } });
        } catch (err) {
            setError(getApiError(err));
        } finally {
            setLoading(false);
        }
    };

    return (
        <main className="auth-page">
            <form className="auth-card" onSubmit={handleSubmit}>
                <h2>Create Account</h2>

                <label htmlFor="name">Name</label>
                <input
                    id="name"
                    name="name"
                    value={form.name}
                    onChange={handleChange}
                    required
                />
                {form.name && !validName(form.name) && (
                    <small> Name must be at least 6 characters long and contain only letters and spaces.</small>
                )}
                <label htmlFor="email">Email</label>
                <input
                    id="email"
                    name="email"
                    type="email"
                    value={form.email}
                    onChange={handleChange}
                    required
                />
                {form.email && !validEmail(form.email) && (
                    <small> Enter a valid email address.</small>
                )}
                <label htmlFor="mobile">Mobile</label>
                <input
                    id="mobile"
                    name="mobile"
                    type="tel"
                    value={form.mobile}
                    onChange={handleChange}
                    maxLength={10}
                    required
                />
                {form.mobile && !validMobile(form.mobile) && (
                    <small> Enter exactly 10 digits .</small>
                )}
                <label htmlFor="password">Password</label>
                <input
                    id="password"
                    name="password"
                    type="password"
                    value={form.password}
                    onChange={handleChange}
                    required
                />
                {form.password && !validPassword(form.password) && (
                    <small> Password must be at least 8 characters with uppercase,lowercase,number and special character.</small>
                )}
                {error && <p className="error">{error}</p>}
                <div className="auth-actions">
                    <button type="submit" disabled={!isValid || loading}>
                        {loading ? "Registering..." : "Register"}
                    </button>
                    <button type="button" className="auth-reset" onClick={handleReset} disabled={loading}>
                        Reset
                    </button>
                </div>

                <p>Already have an account? <Link to="/login">Log in</Link>
                </p>
            </form>
        </main>
    );
}

export default Register;


