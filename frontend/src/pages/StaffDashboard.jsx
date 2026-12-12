import { useEffect, useRef, useState } from "react";
import {
    createCategory, createProduct, deactivateProduct, deleteCategory,
    getAllOrders, updateCategory, updateProduct,
} from "../services/adminService";
import { getProducts } from "../services/productService";
import { getCategories } from "../services/categoryservice";
import { formatDateTime, formatMoney } from "../utils/formatters";
import { getApiError } from "../utils/validators";
import Loader from "../components/Loader";
import "../styles/dashboard.css";

const emptyProduct = {
    product_name: "", description: "", category_id: "", price: "",
    available_quantity: "0", product_url: "", image_url: "",
};

function StaffDashboard({ role }) {
    const isAdmin = role === "admin";
    const [tab, setTab] = useState("orders");
    const [orders, setOrders] = useState([]);
    const [customerSearch, setCustomerSearch] = useState("");
    const [products, setProducts] = useState([]);
    const [categories, setCategories] = useState([]);
    const [loading, setLoading] = useState(true);
    const [busy, setBusy] = useState(false);
    const [error, setError] = useState("");
    const [message, setMessage] = useState("");
    const [refresh, setRefresh] = useState(0);
    const [product, setProduct] = useState(emptyProduct);
    const [productId, setProductId] = useState(null);
    const [categoryName, setCategoryName] = useState("");
    const [categoryId, setCategoryId] = useState(null);
    const submitting = useRef(false);
    const customerQuery = customerSearch.trim().toLowerCase();
    const filteredOrders = orders.filter(order => !customerQuery ||
        order.customer_name.toLowerCase().includes(customerQuery) ||
        order.customer_email.toLowerCase().includes(customerQuery));

    useEffect(() => {
        let active = true;
        async function load() {
            setLoading(true);
            setError("");
            try {
                const [orderData, productData, categoryData] = await Promise.all([
                    getAllOrders(),
                    ...(isAdmin ? [getProducts(), getCategories()] : []),
                ]);
                if (!active) return;
                setOrders(orderData);
                if (isAdmin) {
                    setProducts(productData);
                    setCategories(categoryData);
                }
            } catch (err) {
                if (active) setError(getApiError(err, "Unable to load the dashboard. Please retry."));
            } finally {
                if (active) setLoading(false);
            }
        }
        load();
        return () => { active = false; };
        //reload only when the role or refresh counter changes
    }, [isAdmin, refresh]);
//runs an action, shows success or error feedback, and refreshes the dashboard.
//runAction () for saving changes, prevents duplicate submissions, and refreshes the dashboard after success.
    async function runAction(action, success, onSuccess) {
        if (submitting.current) return;
        submitting.current = true;
        setBusy(true);
        setError("");
        setMessage("");
        try {
            await action();
            onSuccess?.();
            setMessage(success);
            setRefresh(value => value + 1);
        } catch (err) {
            setError(getApiError(err, "Unable to save this change. Please retry."));
        } finally {
            submitting.current = false;
            setBusy(false);
        }
    }

    function resetProduct() {
        setProduct(emptyProduct);
        setProductId(null);
    }

    function resetCategory() {
        setCategoryName("");
        setCategoryId(null);
    }

    function saveProduct(event) {
        event.preventDefault();
        if (!product.product_name.trim()) {
            setError("Enter a product name.");
            return;
        }
        const data = {
            ...product,
            product_name: product.product_name.trim(),
            category_id: Number(product.category_id),
            price: product.price,
            available_quantity: Number(product.available_quantity),
            product_url: product.product_url.trim() || null,
            image_url: product.image_url.trim() || null,
        };
        runAction(
            () => productId ? updateProduct(productId, data) : createProduct(data),
            productId ? "Product updated." : "Product created.",
            resetProduct,
        );
    }

    function saveCategory(event) {
        event.preventDefault();
        if (!categoryName.trim()) {
            setError("Enter a category name.");
            return;
        }
        const data = { category_name: categoryName.trim() };
        runAction(
            () => categoryId ? updateCategory(categoryId, data) : createCategory(data),
            categoryId ? "Category updated." : "Category created.",
            resetCategory,
        );
    }

    function editProduct(item) {
        setProductId(item.product_id);
        setProduct(Object.fromEntries(Object.keys(emptyProduct).map(key => [key, item[key] ?? ""])));
        setMessage("");
        setError("");
    }

    return (
        <section className="staff-dashboard">
            <div className="dashboard-heading">
                <div>
                    <p>{isAdmin ? "Manage the catalog and review all customer orders." : "View all customer orders. Your access is read-only."}</p>
                </div>
                <button type="button" disabled={loading || busy} onClick={() => setRefresh(value => value + 1)}>Refresh</button>
            </div>
            <nav className="dashboard-tabs" aria-label="Dashboard sections">
                <button type="button" aria-current={tab === "orders" ? "page" : undefined} disabled={busy} onClick={() => setTab("orders")}>All Orders</button>
                {isAdmin && <>
                    <button type="button" aria-current={tab === "products" ? "page" : undefined} disabled={busy} onClick={() => setTab("products")}>Products</button>
                    <button type="button" aria-current={tab === "categories" ? "page" : undefined} disabled={busy} onClick={() => setTab("categories")}>Categories</button>
                </>}
            </nav>
            {error && <p className="dashboard-error" role="alert">{error}</p>}
            {message && <p className="dashboard-success" role="status">{message}</p>}
            {loading ? <Loader label="Loading dashboard..." /> : error && orders.length === 0 && !isAdmin ? (
                <p>Use Refresh to retry loading orders.</p>
            ) : <>
                {tab === "orders" && <section aria-labelledby="all-orders-heading">
                    <h2 id="all-orders-heading">All Orders</h2>
                    <div className="dashboard-form">
                        <label htmlFor="order-customer-search">Customer name or email</label>
                        <div className="dashboard-order-filter">
                            <input
                                id="order-customer-search"
                                type="search"
                                placeholder="Enter customer name or email"
                                value={customerSearch}
                                onChange={event => setCustomerSearch(event.target.value)}
                            />
                            <button type="button" disabled={!customerSearch} onClick={() => setCustomerSearch("")}>Clear filter</button>
                        </div>
                        {!error && <p role="status">Showing {filteredOrders.length} of {orders.length} orders.</p>}
                    </div>
                    <div className="dashboard-table">
                        <table>
                            <thead><tr><th>Order ID</th><th>Customer ID</th><th>Customer name</th><th>Email</th><th>Date</th><th>Payment method</th><th>Total</th></tr></thead>
                            <tbody>
                                {filteredOrders.map(order => <tr key={order.order_id}>
                                    <td>{order.order_id}</td><td>{order.user_id}</td>
                                    <td>{order.customer_name}</td><td>{order.customer_email}</td>
                                    <td>{formatDateTime(order.order_date)}</td>
                                    <td>{order.payment_method}</td><td>{formatMoney(order.total_amount)}</td>
                                </tr>)}
                            </tbody>
                        </table>
                    </div>
                    {!error && filteredOrders.length === 0 && <p>{customerQuery ? "No orders match this customer." : "No orders found."}</p>}
                </section>}
                {isAdmin && tab === "products" && <section aria-labelledby="manage-products-heading">
                    <h2 id="manage-products-heading">Manage Products</h2>
                    <form className="dashboard-form" onSubmit={saveProduct}>
                        <fieldset disabled={busy}>
                            <legend>{productId ? `Edit product #${productId}` : "Add product"}</legend>
                            <div className="dashboard-fields">
                                <label>Product name<input required maxLength={150} value={product.product_name} onChange={event => setProduct({ ...product, product_name: event.target.value })} /></label>
                                <label>Category<select required value={product.category_id} onChange={event => setProduct({ ...product, category_id: event.target.value })}>
                                    <option value="">Select category</option>
                                    {categories.map(category => <option key={category.category_id} value={category.category_id}>{category.category_name}</option>)}
                                </select></label>
                                <label>Price<input required type="number" min="0.01" max="99999999.99" step="0.01" value={product.price} onChange={event => setProduct({ ...product, price: event.target.value })} /></label>
                                <label>Stock quantity<input required type="number" min="0" step="1" value={product.available_quantity} onChange={event => setProduct({ ...product, available_quantity: event.target.value })} /></label>
                                <label>Product URL<input type="url" pattern="https?://.+" value={product.product_url} onChange={event => setProduct({ ...product, product_url: event.target.value })} /></label>
                                <label>Image URL<input type="url" pattern="https?://.+" value={product.image_url} onChange={event => setProduct({ ...product, image_url: event.target.value })} /></label>
                                <label className="dashboard-description">Description<textarea value={product.description} onChange={event => setProduct({ ...product, description: event.target.value })} /></label>
                            </div>
                            <div className="dashboard-actions">
                                <button type="submit">{busy ? "Saving..." : productId ? "Save product" : "Create product"}</button>
                                {productId && <button type="button" onClick={resetProduct}>Cancel edit</button>}
                            </div>
                        </fieldset>
                    </form>
                    {!categories.length && <p>Create a category before adding products.</p>}
                    <p>Only active products are listed. Deactivating a product removes it from the storefront.</p>
                    <div className="dashboard-table">
                        <table>
                            <thead><tr><th>ID</th><th>Product</th><th>Category</th><th>Price</th><th>Stock</th><th>Actions</th></tr></thead>
                            <tbody>{products.map(item => <tr key={item.product_id}>
                                <td>{item.product_id}</td><td>{item.product_name}</td>
                                <td>{categories.find(category => category.category_id === item.category_id)?.category_name || item.category_id}</td>
                                <td>{formatMoney(item.price)}</td><td>{item.available_quantity}</td>
                                <td><div className="dashboard-actions">
                                    <button type="button" disabled={busy} onClick={() => editProduct(item)}>Edit <span className="dashboard-sr-only">{item.product_name}</span></button>
                                    <button type="button" disabled={busy} onClick={() => {
                                        if (window.confirm(`Deactivate "${item.product_name}"?`)) {
                                            runAction(() => deactivateProduct(item.product_id), "Product deactivated.", () => {
                                                if (productId === item.product_id) resetProduct();
                                            });
                                        }
                                    }}>Deactivate <span className="dashboard-sr-only">{item.product_name}</span></button>
                                </div></td>
                            </tr>)}</tbody>
                        </table>
                    </div>
                    {!error && !products.length && <p>No active products found.</p>}
                </section>}
                {isAdmin && tab === "categories" && <section aria-labelledby="manage-categories-heading">
                    <h2 id="manage-categories-heading">Manage Categories</h2>
                    <form className="dashboard-form" onSubmit={saveCategory}>
                        <fieldset disabled={busy}>
                            <legend>{categoryId ? `Edit category #${categoryId}` : "Add category"}</legend>
                            <label>Category name<input required maxLength={150} value={categoryName} onChange={event => setCategoryName(event.target.value)} /></label>
                            <div className="dashboard-actions">
                                <button type="submit">{busy ? "Saving..." : categoryId ? "Save category" : "Create category"}</button>
                                {categoryId && <button type="button" onClick={resetCategory}>Cancel edit</button>}
                            </div>
                        </fieldset>
                    </form>
                    <div className="dashboard-table">
                        <table>
                            <thead><tr><th>ID</th><th>Category</th><th>Actions</th></tr></thead>
                            <tbody>{categories.map(category => <tr key={category.category_id}>
                                <td>{category.category_id}</td><td>{category.category_name}</td>
                                <td><div className="dashboard-actions">
                                    <button type="button" disabled={busy} onClick={() => {
                                        setCategoryId(category.category_id);
                                        setCategoryName(category.category_name);
                                        setMessage("");
                                        setError("");
                                    }}>Edit <span className="dashboard-sr-only">{category.category_name}</span></button>
                                    <button type="button" disabled={busy} onClick={() => {
                                        if (window.confirm(`Delete "${category.category_name}"? Categories with associated products cannot be deleted.`)) {
                                            runAction(() => deleteCategory(category.category_id), "Category deleted.", () => {
                                                if (categoryId === category.category_id) resetCategory();
                                            });
                                        }
                                    }}>Delete <span className="dashboard-sr-only">{category.category_name}</span></button>
                                </div></td>
                            </tr>)}</tbody>
                        </table>
                    </div>
                    {!error && !categories.length && <p>No categories found.</p>}
                </section>}
            </>}
        </section>
    );
}

export default StaffDashboard;
