import { useEffect, useState } from "react";
import { useParams, Link } from "react-router-dom";
import api from "../lib/api";
import { trackView, getSessionId } from "../lib/tracker";
import { useCart } from "../lib/CartContext";
import { getProductImage } from "../lib/images";
import RecommendationCarousel from "../components/RecommendationCarousel";
import AddToCartButton from "../components/AddToCartButton";

export default function ProductDetail() {
  const { id } = useParams();
  const [product, setProduct] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const sessionId = getSessionId();
  const { triggerRecsRefresh } = useCart();

  useEffect(() => {
    api
      .get(`/api/v1/products/${id}`)
      .then(async (res) => {
        setProduct(res.data);
        await trackView(Number(id));
        triggerRecsRefresh();
      })
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  }, [id]);

  if (loading) return <p className="p-10 text-gray-500">Loading...</p>;
  if (error) return <p className="p-10 text-red-600">Error: {error}</p>;
  if (!product) return <p className="p-10 text-gray-500">Product not found.</p>;

  return (
    <div className="mx-auto max-w-4xl px-4 py-10">
      <Link to="/products" className="text-indigo-600 hover:underline text-sm">
        &larr; Back to Products
      </Link>

      <div className="mt-6 grid grid-cols-1 gap-8 md:grid-cols-2">
        <img
          src={getProductImage(product)}
          alt={product.title}
          loading="lazy"
          className="w-full rounded-lg bg-gray-200 object-cover"
          onError={(e) => {
            e.target.onerror = null;
            e.target.src = `https://picsum.photos/seed/fallback-${product.id}/500/500`;
          }}
        />
        <div>
          <span className="inline-block rounded-full bg-indigo-100 px-3 py-1 text-sm font-medium text-indigo-700">
            {product.category_name ?? "General"}
          </span>
          <h1 className="mt-3 text-3xl font-bold text-gray-900">
            {product.title}
          </h1>
          <p className="mt-4 text-gray-600 leading-relaxed">
            {product.description}
          </p>
          <p className="mt-6 text-2xl font-bold text-indigo-600">
            ${product.price.toFixed(2)}
          </p>
          <AddToCartButton
            key={product.id}
            product={product}
            className="mt-6 px-6 py-3"
          />
        </div>
      </div>

      <RecommendationCarousel
        title="You Might Also Like"
        endpoint={`/api/v1/recommend/session/${sessionId}`}
      />
    </div>
  );
}
