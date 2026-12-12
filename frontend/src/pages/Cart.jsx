import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { updateCartItem, removeCartItem, clearCart } from "../services/cartService";
import { getProducts } from "../services/productService";
import { getApiError } from "../utils/validators";
import { useAppContext } from "../context/AppContext";
import "../styles/shopping.css";

export default function Cart({ onActionStart }) {
  const { cart, setCart, refreshCart } = useAppContext();
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [quantities, setQuantities] = useState({});
  const [stockByProduct, setStockByProduct] = useState({});


  //load the cart and product stock information, then initialize the quantity inputs.
  const loadCart = useCallback(() => {
    return Promise.all([refreshCart(), getProducts()]).then(([data, products]) => {
      setCart(data);
      setQuantities(Object.fromEntries(data.items.map(item => [item.product_id, String(item.quantity)])));
      setStockByProduct(Object.fromEntries(products.map(product => [product.product_id, product.available_quantity])));
      setError("");
      return true;
    }).catch(err => {
      setCart(null);
      setError(getApiError(err));
      return false;
    }).finally(() => { setLoading(false); });
  }, [refreshCart, setCart]);

  useEffect(() => { loadCart(); }, [loadCart]);
 
  async function act(operation, success) {
    const notify = onActionStart();
    setBusy(true); setError("");
    try {
      await operation();
      setLoading(true);
      if (await loadCart()) notify(success);
    } catch (err) { setError(getApiError(err)); }
    finally { setBusy(false); }
  }

  const items = cart?.items || [];
  const itemCount = items.reduce((total, item) => total + item.quantity, 0);
  return (
    <section className="shopping-page">
      <h1>My Cart</h1>
      {error && <p role="alert" className="shopping-error">{error}</p>}
      {loading ? <p>Loading cart...</p> : !cart ? null : items.length === 0 ? <p>Your cart is empty.</p> : (
        <>
          <div className="shopping-table-wrap">
            <table className="shopping-table">
              <thead><tr><th>Product</th><th>Unit price</th><th>Quantity</th><th>Subtotal</th><th>Action</th></tr></thead>
              <tbody>{items.map(item => {
                //validate the quantity and stock before allowing the item to be updated.
                const quantity = Number(quantities[item.product_id]);
                const stock = stockByProduct[item.product_id];
                const quantityError = !Number.isInteger(quantity) || quantity < 1
                  ? "Quantity must be a positive integer."
                  : !Number.isInteger(stock) || stock < 0
                    ? "Stock information is unavailable for this product."
                    : quantity > stock
                      ? `Only ${stock} available.`
                      : "";
                return (
                <tr key={item.cart_item_id}>
                  <td>{item.product_name}</td>
                  <td>${Number(item.price).toFixed(2)}</td>
                  <td>
                    <div className="quantity-control">
                      <input aria-label={`Quantity for ${item.product_name}`} aria-invalid={Boolean(quantityError)} aria-describedby={quantityError ? `quantity-error-${item.product_id}` : undefined} type="number" min="1" max={stock} step="1" value={quantities[item.product_id] ?? String(item.quantity)} onChange={e => setQuantities(prev => ({...prev, [item.product_id]: e.target.value}))} />
                      <button disabled={busy || Boolean(quantityError)} onClick={() => { if (!busy && !quantityError) act(() => updateCartItem(item.product_id, quantity), "Quantity updated."); }}>Update</button>
                    </div>
                    {quantityError && <p id={`quantity-error-${item.product_id}`} className="shopping-error" role="alert">{quantityError}</p>}
                  </td>
                  <td>${Number(item.subtotal).toFixed(2)}</td>
                  <td><button className="shopping-danger" disabled={busy} onClick={() => act(() => removeCartItem(item.product_id), "Item removed.")}>Remove</button></td>
                </tr>
              ); })}</tbody>
            </table>
          </div>
          <div className="shopping-actions">
            <strong>Total: ${Number(cart.total_amount).toFixed(2)}</strong>
            <strong>Items: {itemCount}</strong>
            <button className="shopping-danger" disabled={busy} onClick={() => { if (window.confirm("Remove all items from cart?")) act(clearCart, "Cart cleared."); }}>Clear Cart</button>
          </div>
          <div className="shopping-actions"><Link className="checkout-link" to="/checkout">Proceed to Checkout</Link></div>
        </>
      )}
    </section>
  );
}
