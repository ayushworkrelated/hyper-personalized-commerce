import { useState } from "react";
import api from "../lib/api";
import { getSessionId } from "../lib/tracker";
import RecommendationCarousel from "../components/RecommendationCarousel";

export default function Home() {
  const [healthStatus, setHealthStatus] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  const sessionId = getSessionId();

  const testApi = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.get("/health");
      setHealthStatus(res.data);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="mx-auto max-w-7xl px-4 py-10">
      <div className="flex flex-col items-center justify-center py-10">
        <h1 className="text-4xl font-bold text-gray-900">
          Hyper-Personalized Commerce
        </h1>
        <p className="mt-4 text-lg text-gray-600">
          AI-powered shopping, tailored just for you.
        </p>

        <button
          onClick={testApi}
          disabled={loading}
          className="mt-8 rounded-lg bg-indigo-600 px-6 py-3 text-white font-semibold hover:bg-indigo-700 disabled:opacity-50 transition-colors"
        >
          {loading ? "Testing..." : "Test API"}
        </button>

        {healthStatus && (
          <div className="mt-6 rounded-lg border border-green-300 bg-green-50 p-4 text-green-800">
            <p className="font-mono text-sm">
              Backend response: {JSON.stringify(healthStatus)}
            </p>
          </div>
        )}

        {error && (
          <div className="mt-6 rounded-lg border border-red-300 bg-red-50 p-4 text-red-800">
            <p className="font-mono text-sm">Error: {error}</p>
          </div>
        )}
      </div>

      <RecommendationCarousel
        title="Personalized For You"
        endpoint={`/api/v1/recommend/session/${sessionId}`}
      />

      <RecommendationCarousel
        title="Trending Now"
        endpoint="/api/v1/recommend/popular"
      />
    </div>
  );
}
