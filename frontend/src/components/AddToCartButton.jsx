import { useState } from "react";
import toast from "react-hot-toast";
import { useCart } from "../lib/CartContext";
import { trackAddToCart } from "../lib/tracker";

export default function AddToCartButton({ product, className = "" }) {
  const { addToCart, triggerRecsRefresh } = useCart();
  const [status, setStatus] = useState("idle"); // idle, loading, success

  const handleClick = async (e) => {
    e.preventDefault();
    e.stopPropagation();

    if (status !== "idle") return;

    setStatus("loading");
    try {
      await trackAddToCart(product.id);
      addToCart(product);
      triggerRecsRefresh();
      toast.success("Item added to your personalized profile!", {
        duration: 3000,
      });
      setStatus("success");
      setTimeout(() => setStatus("idle"), 2000);
    } catch (error) {
      console.error(error);
      toast.error("Failed to add to cart.");
      setStatus("idle");
    }
  };

  const baseClasses =
    "flex items-center justify-center font-semibold rounded-lg transition-colors focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-indigo-500 ";

  if (status === "loading") {
    return (
      <button
        disabled
        className={`${baseClasses} bg-indigo-400 text-white cursor-not-allowed ${className}`}
      >
        <svg
          className="animate-spin -ml-1 mr-2 h-5 w-5 text-white"
          xmlns="http://www.w3.org/2000/svg"
          fill="none"
          viewBox="0 0 24 24"
        >
          <circle
            className="opacity-25"
            cx="12"
            cy="12"
            r="10"
            stroke="currentColor"
            strokeWidth="4"
          ></circle>
          <path
            className="opacity-75"
            fill="currentColor"
            d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"
          ></path>
        </svg>
        Adding...
      </button>
    );
  }

  if (status === "success") {
    return (
      <button
        disabled
        className={`${baseClasses} bg-green-500 text-white ${className}`}
      >
        <svg
          className="mr-2 h-5 w-5"
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
          viewBox="0 0 24 24"
        >
          <path strokeLinecap="round" strokeLinejoin="round" d="M5 13l4 4L19 7" />
        </svg>
        Added!
      </button>
    );
  }

  return (
    <button
      onClick={handleClick}
      className={`${baseClasses} bg-indigo-600 text-white hover:bg-indigo-700 ${className}`}
    >
      Add to Cart
    </button>
  );
}
