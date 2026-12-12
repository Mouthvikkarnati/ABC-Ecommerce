import { lazy, Suspense, useCallback, useEffect, useRef, useState } from "react";
import { BrowserRouter, Routes, Route, Navigate, useNavigate, useLocation } from "react-router-dom";
import MainLayout from "./components/MainLayout";
import Loader from "./components/Loader";
import ProtectedRoute from "./components/ProtectedRoute";
import { addCartItem } from "./services/cartService";
import { getProducts } from "./services/productService";
import { getCategories } from "./services/categoryservice";
import { getApiError } from "./utils/validators";
import { getRoleHome, getUserRole, STAFF_ROLES } from "./utils/roles";
import { useAppContext } from "./context/AppContext";
import "./styles/auth.css";
import "./styles/layout.css";
import "./styles/checkout-links.css";

const Home = lazy(() => import("./pages/Home"));
const Login = lazy(() => import("./pages/Login"));
const Register = lazy(() => import("./pages/Registration"));
const EmailVerification = lazy(() => import("./pages/EmailVerification"));
const ForgotPassword = lazy(() => import("./pages/ForgotPassword"));
const Cart = lazy(() => import("./pages/Cart"));
const Orders = lazy(() => import("./pages/Orders"));
const Checkout = lazy(() => import("./pages/Checkout"));
const ProductDetails = lazy(() => import("./pages/ProductDetails"));
const OrderDetails = lazy(() => import("./pages/OrderDetails"));
const Profile = lazy(() => import("./pages/Profile"));
const NotFound = lazy(() => import("./pages/NotFound"));
const StaffDashboard = lazy(() => import("./pages/StaffDashboard"));
const FulfillmentDashboard = lazy(() => import("./pages/FulfillmentDashboard"));
const SuperAdminDashboard = lazy(() => import("./pages/SuperAdminDashboard"));

function ShoppingApp() {
  const navigate = useNavigate();
  const { pathname, key: locationKey } = useLocation();
  const { token, sessionId, sessionReady, endSession, isCurrentToken, refreshCart, clearCartState } = useAppContext();
  const role = getUserRole(token);
  const isAuthenticated = Boolean(role);
  const isStaff = STAFF_ROLES.includes(role);
  const [products, setProducts] = useState([]);
  const [categories, setCategories] = useState([]);
  const [search, setSearch] = useState("");
  const [selectedCategory, setSelectedCategory] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [catalogRefreshKey, setCatalogRefreshKey] = useState(0);
  const [cartMessage, setCartMessage] = useState(null);
  const notificationAction = useRef(0);

  const beginNotification = useCallback(() => {
    const action = ++notificationAction.current;
    setCartMessage(null);
    return (text) => {
      if (action !== notificationAction.current || !isCurrentToken(token)) return;
      setCartMessage(text ? { text, locationKey, token } : null);
    };
  }, [isCurrentToken, locationKey, token]);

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
    if (isStaff) return;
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
  }, [catalogRefreshKey, pathname, isStaff]);

  const handleAddToCart = async (product, quantity = 1) => {
    if (!isAuthenticated) {
      localStorage.setItem("pendingCartItem", JSON.stringify({ product_id: product.product_id, quantity }));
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
      try {
        await refreshCart();
      } catch (err) {
        notify(getApiError(err, "Product added, but unable to refresh your cart."));
        return true;
      }
      notify(`${product.product_name} added to cart.`);
      return true;
    } catch (err) {
      notify(getApiError(err, "Unable to add product to cart."));
      return false;
    }
  };

  if (!sessionReady) return <Loader label="Restoring your session..." />;

  return (
    <MainLayout
      isAuthenticated={isAuthenticated}
      role={role}
      onLogout={() => {
        beginNotification();
        endSession();
      }}
      categories={categories}
      search={search}
      onSearchChange={setSearch}
      onCategoryChange={setSelectedCategory}
    >
      {cartMessage?.locationKey === locationKey && cartMessage.token === token && <p role="status" style={{ margin: "0 0 12px", color: "#374151" }}>{cartMessage.text}</p>}
      <Suspense fallback={<Loader label="Loading page..." />}>
        <Routes>
          <Route path="/" element={isStaff ? <Navigate to={getRoleHome(role)} replace /> :
           <Home products={products} categories={categories} search={search} selectedCategory={selectedCategory} loading={loading} error={error} onAddToCart={handleAddToCart} />} />
          <Route path="/products" element={<Navigate to="/" replace />} />
          <Route path="/login" element={isStaff ? <Navigate to={getRoleHome(role)} replace /> : <Login />} />
          <Route path="/register" element={isStaff ? <Navigate to={getRoleHome(role)} replace /> : <Register />} />
          <Route path="/verify-email" element={<EmailVerification />} />
          <Route path="/forgot-password" element={<ForgotPassword />} />
          <Route path="/cart" element={<ProtectedRoute isAuthenticated={isAuthenticated} role={role}><Cart onActionStart={beginNotification} /></ProtectedRoute>} />
          <Route path="/checkout" element={<ProtectedRoute isAuthenticated={isAuthenticated} role={role}><Checkout onOrderPlaced={(message) => {
            beginNotification()(message);
            clearCartState();
            setCatalogRefreshKey(value => value + 1);
          }} /></ProtectedRoute>} />
          <Route path="/products/:productId" element={isStaff ? <Navigate to={getRoleHome(role)} replace /> : <ProductDetails categories={categories} onAddToCart={handleAddToCart} isAuthenticated={isAuthenticated} />} />
          <Route path="/orders" element={<ProtectedRoute isAuthenticated={isAuthenticated} role={role}><Orders /></ProtectedRoute>} />
          <Route path="/orders/:orderId" element={<ProtectedRoute isAuthenticated={isAuthenticated} role={role}><OrderDetails /></ProtectedRoute>} />
          <Route path="/profile" element={<ProtectedRoute isAuthenticated={isAuthenticated} role={role} allowedRoles={["customer", ...STAFF_ROLES]}><Profile /></ProtectedRoute>} />
          {STAFF_ROLES.map(staffRole => (
            <Route key={staffRole} path={`/${staffRole}`} element={
              <ProtectedRoute isAuthenticated={isAuthenticated} role={role} allowedRoles={[staffRole, "super_admin"]}>
                {staffRole === "super_admin" ? <SuperAdminDashboard key={sessionId} /> :
                  ["manager", "delivery_agent"].includes(staffRole)
                    ? <FulfillmentDashboard key={`${sessionId}:${staffRole}`} role={staffRole} />
                    : <StaffDashboard key={`${sessionId}:${staffRole}`} role={staffRole} />}
              </ProtectedRoute>
            } />
          ))}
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
