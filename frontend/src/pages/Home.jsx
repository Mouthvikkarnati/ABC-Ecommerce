import { useMemo } from "react";
import ProductCard from "../components/ProductCard";
import "../styles/home.css";

function Home({ products = [], categories = [], search = "", selectedCategory = "", loading = false, error = "", onAddToCart }) {
  const filteredProducts = useMemo(() => {
    const query = search.trim().toLowerCase();
    return products.filter((product) => {
      const category = categories.find((item) => String(item.category_id) === String(product.category_id));
      const categoryName = category?.category_name || "";
      const matchesCategory = selectedCategory === "" || String(product.category_id) === String(selectedCategory);
      const matchesSearch = !query || product.product_name?.toLowerCase().includes(query) || categoryName.toLowerCase().includes(query);
      return matchesCategory && matchesSearch;
    });
  }, [products, categories, search, selectedCategory]);

  return (
    <section className="products-page">
      <h1>Our Products</h1>
      {loading && <p>Loading products...</p>}
      {error && <p className="product-error">{error}</p>}
      {!loading && !error && filteredProducts.length === 0 && <p>No products found.</p>}
      {!loading && !error && (
        <div className="products-grid">
          {filteredProducts.map((product) => {
            const category = categories.find((item) => String(item.category_id) === String(product.category_id));
            return (
              <ProductCard
                key={product.product_id}
                product={{ ...product, category_name: product.category_name || category?.category_name || "Uncategorized" }}
                onAddToCart={onAddToCart}
              />
            );
          })}
        </div>
      )}
    </section>
  );
}

export default Home;
