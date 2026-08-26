import { ratingColorVar, isRealRating } from '../utils/ratingStyles';
import { formatCurrency, formatNumber } from '../utils/format.js';
import './StockCard.css';

// A compact row for one stock, used on the category pages.
//
// Every numeric field goes through the shared formatters, which handle
// null/undefined by rendering an em-dash. The previous version called
// `price.toFixed(2)` directly behind an `!== undefined` check, which still
// crashed on an explicit null.
function StockCard({ symbol, name, price, rating, score, subtitle, onClick }) {
  return (
    <button type="button" className="stock-card" onClick={onClick}>
      <div className="stock-card-main">
        <div className="stock-card-symbol">{symbol}</div>
        {name && <div className="stock-card-name">{name}</div>}
        {subtitle && <div className="stock-card-subtitle">{subtitle}</div>}
      </div>

      <div className="stock-card-numbers">
        {price != null && <div className="stock-card-price">{formatCurrency(price)}</div>}

        {rating && (
          <div className="stock-card-rating" style={{ color: ratingColorVar(rating) }}>
            {rating}
          </div>
        )}

        {/* Suppressed for "Insufficient Data", where a score would imply a
            confidence the underlying data doesn't support. */}
        {score != null && isRealRating(rating) && (
          <div className="stock-card-score">{formatNumber(score, 1)} / 10</div>
        )}
      </div>
    </button>
  );
}

export default StockCard;
