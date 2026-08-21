// Maps a rating label (e.g. "Strong Setup") to a CSS color variable name.
// Kept in one place so every component that shows a rating (StockCard,
// MarketCapCard, StockDetail...) stays visually consistent.
export function ratingColorVar(rating) {
  switch (rating) {
    case 'Strong Setup':
      return 'var(--accent-green)';
    case 'Steady':
      return 'var(--accent-blue)';
    case 'Watchlist':
      return 'var(--accent-amber)';
    case 'Cautious':
      return 'var(--accent-red)';
    default:
      return 'var(--text-secondary)';
  }
}
