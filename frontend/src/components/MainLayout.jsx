import Header from "./Header";
import Navbar from "./Navbar";
import Footer from "./Footer";

function MainLayout({ children, isAuthenticated, onLogout, categories, search, onSearchChange, onCategoryChange }) {
  return (
    <div className="app-layout">
      <Header isAuthenticated={isAuthenticated} onLogout={onLogout} />
      <Navbar categories={categories} search={search} onSearchChange={onSearchChange} onCategoryChange={onCategoryChange} isAuthenticated={isAuthenticated} />
      <main className="main-content">{children}</main>
      <Footer />
    </div>
  );
}

export default MainLayout;
