import {Link,useNavigate} from "react-router-dom";
//alternateway:function ProductCard(props) {
            //    const product = props.product;
            //    const onAddToCart = props.onAddToCart;}
function ProductCard({ product, onAddToCart }) {
    const quantity = Number(product.available_quantity ?? 0);
    const inStock = quantity > 0;
    const navigate = useNavigate();
    const openProductDetails = () => navigate(`/products/${product.product_id}`);
    return (
        <div className="product-card" role="link"
        tabIndex={0} onClick={openProductDetails} onKeyDown={
            (event) => { if (event.target === event.currentTarget && 
            (event.key === "Enter"|| event.key === " "))
             { event.preventDefault(); openProductDetails(); } }}>
            {product.image_url ? (
                <img src={product.image_url} alt={product.product_name} className="product-image" />
            ) : (
                <div className="product-image-placeholder">No Image</div>    
            )}

            <div className="product-info">
                <h3><Link to={`/products/${product.product_id}`} className="product-name-link" onClick={openProductDetails}>{product.product_name}</Link></h3>

                <p>
                    Category: {product.category_name ||"Uncategorized"}
                </p>

                <p className="product-description">
                    {product.description || "No description available."}
                </p>


                <p className="product-price">
                    ${Number(product.price).toFixed(2)}
                </p>

                <p className={inStock ? "in-stock" : "out-of-stock"}>
                    {inStock ? "In Stock": "Out of Stock"}
                </p>

                <button type="button" onClick={(event) => { event.stopPropagation(); onAddToCart(product); }} disabled={!inStock} className="add-cart-btn">
                    {inStock ? "Add to Cart" : "Out of Stock"}
                </button>
            </div>
        </div>       
    );
}

export default ProductCard;