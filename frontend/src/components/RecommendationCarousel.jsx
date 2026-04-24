import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import api from "../lib/api";
import { trackClick } from "../lib/tracker";
import { useCart } from "../lib/CartContext";
import { getProductImage } from "../lib/images";

export default function RecommendationCarousel({
  title = "Popular Products",
  endpoint = "/api/v1/recommend/popular",
}) {
  const [products, setProducts] = useState([]);
  const [loading, setLoading] = useState(true);
  const scrollRef = useRef(null);
  const { recsRefreshKey } = useCart();

  useEffect(() => {
    api
      .get(endpoint)
      .then((res) => setProducts(res.data))
      .catch(() => {})
      .finally(() => setLoading(false));
  }, [endpoint, recsRefreshKey]);

  const scroll = (dir) => {
    if (scrollRef.current) {
      scrollRef.current.scrollBy({ left: dir * 280, behavior: "smooth" });
    }
  };

  if (loading) {
    return (
      <div className="py-6">
               {" "}
        <h2 className="text-xl font-bold text-gray-900 mb-4">{title}</h2>       {" "}
        <p className="text-gray-400">Loading recommendations…</p>     {" "}
      </div>
    );
  }

  if (products.length === 0) return null;

  return (
    <div className="py-6">
           {" "}
      <div className="flex items-center justify-between mb-4">
                <h2 className="text-xl font-bold text-gray-900">{title}</h2>   
           {" "}
        <div className="flex gap-2">
                   {" "}
          <button
            onClick={() => scroll(-1)}
            className="rounded-full border border-gray-300 p-2 text-gray-600 hover:bg-gray-100 transition-colors"
            aria-label="Scroll left"
          >
                        &#8592;          {" "}
          </button>
                   {" "}
          <button
            onClick={() => scroll(1)}
            className="rounded-full border border-gray-300 p-2 text-gray-600 hover:bg-gray-100 transition-colors"
            aria-label="Scroll right"
          >
                        &#8594;          {" "}
          </button>
                 {" "}
        </div>
             {" "}
      </div>
           {" "}
      <div
        ref={scrollRef}
        className="flex gap-4 overflow-x-auto scroll-smooth pb-2"
        style={{ scrollbarWidth: "none" }}
      >
               {" "}
        {products.map((p) => (
          <Link
            key={p.id}
            to={`/products/${p.id}`}
            onClick={() => trackClick(p.id)}
            className="flex-shrink-0 w-60 rounded-lg border bg-white p-3 shadow-sm hover:shadow-md transition-shadow"
          >
                       {" "}
            <img
              src={getProductImage(p, 320, 240)}
              alt={p.title}
              loading="lazy"
              className="h-36 w-full rounded bg-gray-200 object-cover mb-3"
              onError={(e) => {
                e.target.onerror = null;
                e.target.src = `https://picsum.photos/seed/fallback-${p.id}/400/300`;
              }}
            />
                       {" "}
            <span className="inline-block rounded-full bg-indigo-100 px-2 py-0.5 text-xs font-medium text-indigo-700 mb-1">
                            {p.category_name ?? "General"}           {" "}
            </span>
                       {" "}
            <h3 className="font-semibold text-gray-800 text-sm truncate">
                            {p.title}           {" "}
            </h3>
                       {" "}
            <p className="mt-1 text-lg font-bold text-indigo-600">
                            ${p.price.toFixed(2)}           {" "}
            </p>
                     {" "}
          </Link>
        ))}
             {" "}
      </div>
         {" "}
    </div>
  );
}
