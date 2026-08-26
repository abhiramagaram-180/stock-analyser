// ============================================================================
// api.js - the ONE place that knows how to talk to the backend.
//
// Previously every page hardcoded its own copy of the base URL, so changing
// it meant editing three files and hoping none were missed. Now it's set
// once here, and can be overridden at build time without touching code:
//
//     VITE_API_BASE_URL=http://192.168.1.50:8000 npm run build
//
// That's what makes it possible to serve this to another machine on the
// home network (or a deployed backend) without a code change.
// ============================================================================

export const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL?.replace(/\/$/, '') || 'http://127.0.0.1:8000';

// How long to wait before giving up on a request. Without this, a backend
// that's started but wedged leaves the UI spinning forever with no
// explanation - a timeout at least produces an actionable error message.
const REQUEST_TIMEOUT_MS = 15000;

/**
 * An API failure with enough context for the UI to say something useful.
 * `status` is the HTTP code when there was a response, or null for a
 * network-level failure (backend down, DNS, timeout).
 */
export class ApiError extends Error {
  constructor(message, { status = null, isNetworkError = false } = {}) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.isNetworkError = isNetworkError;
  }
}

async function request(path, { signal } = {}) {
  // Combine the caller's abort signal (used for cleanup on unmount) with
  // our own timeout, so whichever fires first cancels the request.
  const timeoutController = new AbortController();
  const timeoutId = setTimeout(() => timeoutController.abort(), REQUEST_TIMEOUT_MS);

  const onCallerAbort = () => timeoutController.abort();
  if (signal) {
    if (signal.aborted) timeoutController.abort();
    else signal.addEventListener('abort', onCallerAbort);
  }

  try {
    const response = await fetch(`${API_BASE_URL}${path}`, {
      signal: timeoutController.signal,
      headers: { Accept: 'application/json' },
    });

    if (!response.ok) {
      // FastAPI puts a human-readable explanation in `detail`; surface it
      // rather than a bare status code, since it's usually the clearest
      // description of what went wrong.
      let detail = `Request failed with status ${response.status}`;
      try {
        const body = await response.json();
        if (body?.detail) detail = body.detail;
      } catch {
        // Non-JSON error body - keep the generic message.
      }
      throw new ApiError(detail, { status: response.status });
    }

    return await response.json();
  } catch (error) {
    if (error instanceof ApiError) throw error;

    // A caller-initiated abort is normal cleanup, not a failure - rethrow
    // it untouched so callers can recognise and ignore it.
    if (error.name === 'AbortError' && signal?.aborted) throw error;

    if (error.name === 'AbortError') {
      throw new ApiError('The backend took too long to respond.', { isNetworkError: true });
    }

    throw new ApiError(
      "Couldn't reach the backend. Is it running on " + API_BASE_URL + '?',
      { isNetworkError: true }
    );
  } finally {
    clearTimeout(timeoutId);
    if (signal) signal.removeEventListener('abort', onCallerAbort);
  }
}

/** Backend configuration: which data provider is active, how many stocks exist. */
export function fetchMeta(options) {
  return request('/api/meta', options);
}

/** Every stock the backend can serve. Cheap - no analysis is run. */
export function fetchStocks(options) {
  return request('/api/stocks', options);
}

/** Full analysis for one stock. This is the expensive one - fetch on demand only. */
export function fetchStockAnalysis(symbol, options) {
  return request(`/api/stocks/${encodeURIComponent(symbol)}`, options);
}

/** Price + moving-average series for all four chart ranges. */
export function fetchStockChart(symbol, options) {
  return request(`/api/stocks/${encodeURIComponent(symbol)}/chart`, options);
}

/** Sector peers with comparison metrics, computed server-side in one call. */
export function fetchStockPeers(symbol, options) {
  return request(`/api/stocks/${encodeURIComponent(symbol)}/peers`, options);
}
