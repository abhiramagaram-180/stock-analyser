import './StateMessage.css';

// Consistent loading / empty / error presentation for the whole app.
//
// Before this, each page invented its own: some showed a bare "Loading...",
// some showed nothing at all, and error text was styled as an empty state
// so a real failure looked identical to "there's nothing here". Those are
// very different things and now look different.

/** Animated placeholder bars shown while real content loads. */
export function LoadingSkeleton({ rows = 3, height = 64 }) {
  return (
    <div className="skeleton-group" aria-busy="true" aria-live="polite">
      <span className="visually-hidden">Loading…</span>
      {Array.from({ length: rows }, (_, index) => (
        <div key={index} className="skeleton" style={{ height }} />
      ))}
    </div>
  );
}

/** "Nothing here" - a legitimate answer, not a failure. */
export function EmptyState({ title, hint }) {
  return (
    <div className="state-message state-message-empty">
      <p className="state-message-title">{title}</p>
      {hint && <p className="state-message-hint">{hint}</p>}
    </div>
  );
}

/**
 * Something actually went wrong. Always offers a retry, because the most
 * common cause by far is "the backend wasn't started yet" - which is fixed
 * in seconds and shouldn't require a full page reload to recover from.
 */
export function ErrorState({ title, message, onRetry }) {
  return (
    <div className="state-message state-message-error" role="alert">
      <p className="state-message-title">{title}</p>
      {message && <p className="state-message-hint">{message}</p>}
      {onRetry && (
        <button type="button" className="state-message-retry" onClick={onRetry}>
          Try again
        </button>
      )}
    </div>
  );
}
