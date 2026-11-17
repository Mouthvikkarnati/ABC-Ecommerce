import {useState, useRef, useEffect} from "react";
import {Link, useNavigate} from "react-router-dom";
import { useAppContext } from "../context/AppContext";

function Navbar({categories,search,onSearchChange,onCategoryChange,isAuthenticated}) {
    const [showSearch, setShowSearch] = useState(false);
    const [showCategories, setshowCategories] = useState(false);
    const navigate = useNavigate();
    const categoriesRef = useRef(null);
    const { cart } = useAppContext();
    const cartItemCount = Array.isArray(cart?.items)
        ? cart.items.reduce((total, item) => total + Number(item.quantity || 0), 0)
        : 0;

    useEffect(() => {
        const handleClickOutside = (event) => {
            if (categoriesRef.current && !categoriesRef.current.contains(event.target)) {
                setshowCategories(false);
            }
        };
        document.addEventListener("pointerdown", handleClickOutside);
        return () => {
            document.removeEventListener("pointerdown", handleClickOutside);
        };
    }, []);

    const selectCategory = (category) => {
        onCategoryChange(category)
        setshowCategories(false)
        navigate("/");
    };

    return (
      <nav className="site-navbar">
        <div className="nav-left">
          <div className="categories-menu" ref={categoriesRef}>
            <button type="button" className="nav-button" onClick={() => 
            setshowCategories(!showCategories)} aria-expanded={showCategories} >
              Categories
            </button>
            {showCategories && (
              <div className="categories-dropdown">
                <button onClick={() => selectCategory("")}>
                  All categories
                </button>
                {categories.map((category) => (
                  <button key={category.category_id} type="button" onClick={() => selectCategory(category.category_id)}>
                    {category.category_name}
                  </button>
                ))}
              </div>
            )}
          </div>
          <Link to={isAuthenticated ? "/cart" : "/login"} className="nav-cart">
            <span className="cart-icon-wrapper">
              🛒
              {isAuthenticated && cartItemCount > 0 && (
                <span className="cart-badge">{cartItemCount}</span>
              )}
            </span>
            Cart
          </Link>
        </div>
        {/* Search function */}
        <div className="nav-right">
          {showSearch ?(
            <div className="nav-search">
            <input
              type="search"
              value={search}
              onChange={(e) => {
                onSearchChange(e.target.value);
                navigate("/");
              }}
              placeholder="Search..."
              aria-label="Search products or categories"
              autoFocus
            />
            <button type="button" onClick={() => {setShowSearch(false);onSearchChange("")}}
              aria-label="Close search">
              X
            </button>
            </div>
          ) : (
            <button type="button" className="nav-button" onClick={() => {setShowSearch(true);navigate("/");}}>
              🔍︎Search 
            </button>
          )}
        </div>
      </nav>
    );

}

export default Navbar;