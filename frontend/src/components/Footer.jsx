import { Link } from "react-router-dom";

function Footer() {
  return (
    <footer className="site-footer">
      <div className="footer-content">
        <div className="footer-section">
          <h3>ABC Online Shopping</h3>
          <p>Your one-stop online shopping destination.</p>
        </div>
        <div className="footer-section">
          <h3>Quick Links</h3>
          <Link to="/">Products</Link>
          <Link to="/cart">Cart</Link>
          <Link to="/orders">My Orders</Link>
        </div>
        <div className="footer-section">
          <h3>Follow Us</h3>
          <p>Facebook</p>
          <p>Twitter</p>
          <p>Instagram</p>
        </div>
        <div className="footer-section">
          <h3>Contact Us</h3>
          <p>Customer Support</p>
          <p>Contact details coming soon</p>
        </div>
      </div>
      <div className="footer-bottom">
        © {new Date().getFullYear()} ABC Online Shopping. All rights reserved.
      </div>
    </footer>
  );
}

export default Footer;
