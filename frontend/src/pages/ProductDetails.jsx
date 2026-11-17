import { useEffect, useRef, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { getProduct } from "../services/productService";
import Loader from "../components/Loader";
import { getApiError } from "../utils/validators";
import { formatMoney } from "../utils/formatters";
import { useAppContext } from "../context/AppContext";
import "../styles/product-details.css";

export default function ProductDetails({ categories = [], onAddToCart, isAuthenticated }) {
 //getting id to load the product details
  const { productId } = useParams();
  return <ProductDetailsContent key={productId}
   productId={productId} categories={categories} onAddToCart={onAddToCart} isAuthenticated={isAuthenticated} />;
}

function ProductDetailsContent({ productId, categories, onAddToCart, isAuthenticated }) {
  const navigate = useNavigate();
  const { token, isCurrentToken } = useAppContext();
  const [product, setProduct] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [imageFailed, setImageFailed] = useState(false);
  const [adding, setAdding] = useState(false);
  const [quantity, setQuantity] = useState(1);
  const [buying, setBuying] = useState(false);
  const purchasePending = useRef(false);
  const mounted = useRef(true);

  useEffect(() => {
    let active = true;
    mounted.current = true;
    getProduct(productId)
    //This page fetches one product directly.
    //  It does not fetch all products and search through them.
      .then((data) => { if (active) setProduct(data); })
      .catch((err) => {
        if (active) setError(getApiError(err, "Unable to load this product."));
      })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; mounted.current = false; };
  }, [productId]);

  if (loading) return <Loader label="Loading product..." />;
  if (error) return <p className="shopping-error" role="alert">{error}</p>;
  if (!product) return <p>Product not found.</p>;

  const category = categories.find((c) => String(c.category_id) === String(product.category_id));
  const stock = Number(product.available_quantity ?? 0);
  const inStock = Number.isInteger(stock) && stock > 0;
  const validQuantity = Number.isInteger(quantity) && quantity > 0 && quantity <= stock;
  const imageUrl = product.image_url;

  async function addToCart(buyNow = false) {
    if (!inStock || !validQuantity || purchasePending.current || !onAddToCart) return;
    if (buyNow && !isAuthenticated) {
      navigate("/login", { state: { pendingPurchase: { productId: product.product_id, quantity } } });
      return;
    }

    //sets token for the purchase flow
    const purchaseToken = token;
    purchasePending.current = true;
    setAdding(true);
    setBuying(buyNow);
    try {
      const added = await onAddToCart(product, quantity);
      if (added && buyNow && mounted.current && isCurrentToken(purchaseToken)) {
        navigate("/cart");
      }
    } finally {
      purchasePending.current = false;
      if (mounted.current) { setAdding(false); setBuying(false); }
    }
  }

  return (
    <main className="product-detail-page">
      <div className="product-detail-container">
        <Link className="product-detail-back" to="/">← All Products</Link>
        <div className="product-detail-card">
          <div className="product-detail-image-panel">
            {imageUrl && !imageFailed ? (
              <img
                className="product-detail-image"
                src={imageUrl}
                alt={product.product_name}
                onError={() => setImageFailed(true)}
              />
            ) : (
              <p className="product-detail-image-note">
                {imageFailed ? "Product image could not be loaded." : "No Image"}
              </p>
            )}
          </div>
          <div className="product-detail-info">
            <span className="product-detail-category">{category?.category_name || `Category #${product.category_id}`}</span>
            <h1>{product.product_name}</h1>
            <p className="product-detail-description">{product.description || "No description available."}</p>
            <div className="product-detail-price">{formatMoney(product.price)}</div>
            <p className={inStock ? "product-detail-stock available" : "product-detail-stock unavailable"}>
              {inStock ? "● In Stock" : "● Out of Stock"}
            </p>
            <label className="product-detail-quantity" htmlFor="product-quantity">Quantity
              <select id="product-quantity" value={inStock ? quantity : ""} disabled={!inStock || adding} onChange={event => setQuantity(Number(event.target.value))}>
                {inStock ? Array.from({ length: stock }, (_, index) => <option key={index + 1} value={index + 1}>{index + 1}</option>) : <option value="">Out of Stock</option>}
              </select>
            </label>
            <button className="product-detail-cart" type="button" disabled={!validQuantity || adding} onClick={() => addToCart()}>
              {adding && !buying ? "Adding..." : inStock ? "Add to Cart" : "Out of Stock"}
            </button>
            <button className="product-detail-cart product-detail-buy" type="button" disabled={!validQuantity || adding} onClick={() => addToCart(true)}>
              {buying ? "Adding..." : "Buy Now"}
            </button>
          </div>
        </div>
      </div>
    </main>
  );
}
