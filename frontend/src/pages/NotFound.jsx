import { Link } from "react-router-dom";
export default function NotFound() {
  return <section className="shopping-page">
            <h1>Page not found</h1>
            <p>The page you requested does not exist.</p>
            <Link to="/">Back to products</Link>
          </section>;
}
