import './MarketCapCard.css';

// One of the three tier cards on the home page (Large / Mid / Small Cap).
//
// This used to show a single "representative" stock - an arbitrarily picked
// company whose price and rating required a full extra analysis request per
// card. It now shows how many stocks are in the tier, which is more
// informative (it answers "do I have anything here?") and costs nothing:
// the count comes from the stock list the page already loaded.
//
// A tier with zero stocks stays clickable and says so plainly, rather than
// looking broken or hiding itself.
function MarketCapCard({ category, count, onClick }) {
  const isEmpty = count === 0;

  return (
    <button
      type="button"
      className={`market-cap-card ${isEmpty ? 'market-cap-card-empty' : ''}`}
      onClick={onClick}
    >
      <div className="market-cap-label">{category}</div>

      <div className="market-cap-count">{count}</div>
      <div className="market-cap-count-label">
        {count === 1 ? 'stock' : 'stocks'}
      </div>

      {isEmpty && (
        <div className="market-cap-empty-hint">Nothing here yet</div>
      )}
    </button>
  );
}

export default MarketCapCard;
