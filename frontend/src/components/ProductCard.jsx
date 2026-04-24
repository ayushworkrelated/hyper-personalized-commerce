import { Link } from "react-router-dom";
import { trackClick } from "../lib/tracker";
import { getProductImage } from "../lib/images";
import AddToCartButton from "./AddToCartButton";

export default function ProductCard({ product }) {
  return (
    <Link
      to={`/products/${product.id}`}
      onClick={() => trackClick(product.id)}
      className="block rounded-lg border bg-white p-4 shadow-sm hover:shadow-md transition-shadow"
    >
      <img
        src={getProductImage(product)}
        alt={product.title}
        loading="lazy"
        className="h-48 w-full rounded bg-gray-200 mb-4 object-cover"
        onError={(e) => {
          e.target.onerror = null;
          e.target.src = `https://picsum.photos/seed/fallback-${product.id}/500/500`;
        }}
      />
      <span className="inline-block rounded-full bg-indigo-100 px-2 py-0.5 text-xs font-medium text-indigo-700 mb-2">
        {product.category_name ?? "General"}
      </span>
      <h3 className="font-semibold text-gray-800">{product.title}</h3>
      <p className="text-sm text-gray-500 mt-1 line-clamp-2">
        {product.description}
      </p>
      <p className="mt-2 text-lg font-bold text-indigo-600">
        ${product.price.toFixed(2)}
      </p>
      <AddToCartButton product={product} className="w-full mt-4 py-2" />
    </Link>
  );
}
