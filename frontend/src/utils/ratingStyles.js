// Maps a rating label to a colour, kept in one place so every component
// that shows a rating stays consistent.
//
// BUG FIX: this file used to map "Steady", "Watchlist" and "Cautious" -
// labels the backend has never produced. scoring.py emits "Strong Setup",
// "Positive", "Mixed", "Caution", "Weak Setup" and "Insufficient Data", so
// every rating except "Strong Setup" silently fell through to the default
// grey. The labels below now match scoring.py exactly.
const RATING_COLORS = {
  'Strong Setup': 'var(--accent-green)',
  Positive: 'var(--accent-green)',
  Mixed: 'var(--accent-blue)',
  Caution: 'var(--accent-amber)',
  'Weak Setup': 'var(--accent-red)',
  // Deliberately muted: "we don't know" is not a verdict, and colouring it
  // like one would imply a judgement the data doesn't support.
  'Insufficient Data': 'var(--text-tertiary)',
};

export function ratingColorVar(rating) {
  return RATING_COLORS[rating] || 'var(--text-secondary)';
}

/**
 * True when a rating is a real verdict rather than a placeholder. The UI
 * uses this to hide the numeric score for "Insufficient Data" stocks -
 * showing "Insufficient Data 10.0/10" would be actively misleading.
 */
export function isRealRating(rating) {
  return Boolean(rating) && rating !== 'Insufficient Data';
}
