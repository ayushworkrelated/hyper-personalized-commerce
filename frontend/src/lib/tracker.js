import api from "./api";

export function getSessionId() {
  let sid = sessionStorage.getItem("shop_session_id");
  if (!sid) {
    sid = crypto.randomUUID();
    sessionStorage.setItem("shop_session_id", sid);
  }
  return sid;
}

let eventQueue = [];
let flushTimer = null;
const FLUSH_INTERVAL = 2000;

function enqueue(event) {
  eventQueue.push(event);

  if (!flushTimer) {
    flushTimer = setTimeout(flush, FLUSH_INTERVAL);
  }

  // flush immediately once queue hits 10
  if (eventQueue.length >= 10) {
    flush();
  }
}

function flush() {
  clearTimeout(flushTimer);
  flushTimer = null;

  const batch = eventQueue.splice(0);
  for (const event of batch) {
    // fire-and-forget – don't block UI
    api.post("/api/track", event).catch(() => {});
  }
}

/**
 * Send an event immediately (bypass the queue).
 * Returns the axios promise so callers can await it.
 */
function sendImmediate(event) {
  return api.post("/api/track", event).catch(() => {});
}

export function trackView(productId, metadata = {}) {
  // Important event → send immediately so backend can re-rank before carousel refetch
  return sendImmediate({
    session_id: getSessionId(),
    event_type: "view_item",
    product_id: productId,
    timestamp: new Date().toISOString(),
    metadata_: metadata,
  });
}

export function trackClick(productId, metadata = {}) {
  enqueue({
    session_id: getSessionId(),
    event_type: "click_item",
    product_id: productId,
    timestamp: new Date().toISOString(),
    metadata_: metadata,
  });
}

export function trackAddToCart(productId, metadata = {}) {
  // Important event → send immediately
  return sendImmediate({
    session_id: getSessionId(),
    event_type: "add_to_cart",
    product_id: productId,
    timestamp: new Date().toISOString(),
    metadata_: metadata,
  });
}
