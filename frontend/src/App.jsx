import { lazy, Suspense, useCallback, useEffect, useRef, useState } from "react";
import { BrowserRouter, Routes, Route, Navigate, useNavigate, useLocation } from "react-router-dom";
import MainLayout from "./components/MainLayout";
import Loader from "./components/Loader";
import ProtectedRoute from "./components/ProtectedRoute";
import { addCartItem } from "./services/cartService";
import { getProducts } from "./services/productService";
import { getCategories } from "./services/categoryService";
import { getApiError } from "./utils/validators";
import "./styles/auth.css";
import "./styles/layout.css";
import "./styles/checkout-links.css";

const Home = lazy(() => import("./pages/Home"));
const Login = lazy(() => import("./pages/Login"));
const Register = lazy(() => import("./pages/Registration"));
const Cart = lazy(() => import("./pages/Cart"));
const Orders = lazy(() => import("./pages/Orders"));
const Checkout = lazy(() => import("./pages/Checkout"));
const ProductDetails = lazy(() => import("./pages/ProductDetails"));
const OrderDetails = lazy(() => import("./pages/OrderDetails"));
const Profile = lazy(() => import("./pages/Profile"));
const NotFound = lazy(() => import("./pages/NotFound"));

function ShoppingApp() {
  const navigate = useNavigate();
  const { pathname, key: locationKey } = useLocation();
  const token = localStorage.getItem("access_token");
  const [isAuthenticated, setIsAuthenticated] = useState(Boolean(token));
  const [products, setProducts] = useState([]);
  const [categories, setCategories] = useState([]);
  const [search, setSearch] = useState("");
  const [selectedCategory, setSelectedCategory] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [cartRefreshKey, setCartRefreshKey] = useState(0);
  const [catalogRefreshKey, setCatalogRefreshKey] = useState(0);
  const [cartMessage, setCartMessage] = useState(null);
  const notificationAction = useRef(0);

  const beginNotification = useCallback(() => {
    const action = ++notificationAction.current;
    setCartMessage(null);
    return (text) => {
      if (action !== notificationAction.current || token !== localStorage.getItem("access_token")) return;
      setCartMessage(text ? { text, locationKey, token } : null);
    };
  }, [locationKey, token]);

  useEffect(() => {
    return () => {
      notificationAction.current += 1;
      setCartMessage(null);
    };
  }, [locationKey, token, isAuthenticated]);

  useEffect(() => {
    if (!cartMessage) return;
    const timer = setTimeout(() => setCartMessage(null), 2000);
    return () => clearTimeout(timer);
  }, [cartMessage]);

  useEffect(() => {
    let active = true;
    async function loadData() {
      try {
        setLoading(true);
        setError("");
        const [productData, categoryData] = await Promise.all([getProducts(), getCategories()]);
        if (!active) return;
        setProducts(Array.isArray(productData) ? productData : productData.items || productData.products || []);
        setCategories(Array.isArray(categoryData) ? categoryData : categoryData.items || categoryData.categories || []);
      } catch (err) {
        if (active) setError(getApiError(err, "Unable to load products or categories."));
      } finally {
        if (active) setLoading(false);
      }
    }
    loadData();
    return () => { active = false; };
  }, [catalogRefreshKey, pathname]);

  const handleAddToCart = async (product, quantity = 1) => {
    if (!isAuthenticated) {
      navigate("/login");
      return false;
    }
    const notify = beginNotification();
    if (!Number.isInteger(quantity) || quantity < 1 || quantity > Number(product.available_quantity)) {
      notify("Select a valid quantity within the available stock.");
      return false;
    }
    try {
      await addCartItem(product.product_id, quantity);
      setCartRefreshKey(value => value + 1);
      notify(`${product.product_name} added to cart.`);
      return true;
    } catch (err) {
      notify(getApiError(err, "Unable to add product to cart."));
      return false;
    }
  };

  return (
    <MainLayout
      isAuthenticated={isAuthenticated}
      onLogout={() => {
        beginNotification();
        setIsAuthenticated(false);
      }}
      categories={categories}
      search={search}
      onSearchChange={setSearch}
      onCategoryChange={setSelectedCategory}
    >
      {cartMessage?.locationKey === locationKey && cartMessage.token === token && <p role="status" style={{ margin: "0 0 12px", color: "#374151" }}>{cartMessage.text}</p>}
      <Suspense fallback={<Loader label="Loading page..." />}>
        <Routes>
          <Route path="/" element={<Home products={products} categories={categories} search={search} selectedCategory={selectedCategory} loading={loading} error={error} onAddToCart={handleAddToCart} />} />
          <Route path="/products" element={<Navigate to="/" replace />} />
          <Route path="/login" element={<Login onLogin={() => {
            beginNotification();
            setIsAuthenticated(true);
          }} />} />
          <Route path="/register" element={<Register />} />
          <Route path="/cart" element={<ProtectedRoute isAuthenticated={isAuthenticated}><Cart refreshKey={cartRefreshKey} onActionStart={beginNotification} /></ProtectedRoute>} />
          <Route path="/checkout" element={<ProtectedRoute isAuthenticated={isAuthenticated}><Checkout onOrderPlaced={(message) => {
            beginNotification()(message);
            setCatalogRefreshKey(value => value + 1);
            setCartRefreshKey(value => value + 1);
          }} /></ProtectedRoute>} />
          <Route path="/products/:productId" element={<ProductDetails categories={categories} onAddToCart={handleAddToCart} isAuthenticated={isAuthenticated} />} />
          <Route path="/orders" element={<ProtectedRoute isAuthenticated={isAuthenticated}><Orders /></ProtectedRoute>} />
          <Route path="/orders/:orderId" element={<ProtectedRoute isAuthenticated={isAuthenticated}><OrderDetails /></ProtectedRoute>} />
          <Route path="/profile" element={<ProtectedRoute isAuthenticated={isAuthenticated}><Profile /></ProtectedRoute>} />
          <Route path="*" element={<NotFound />} />
        </Routes>
      </Suspense>
    </MainLayout>
  );
}

function App() {
  return <BrowserRouter><ShoppingApp /></BrowserRouter>;
}

export default App;
