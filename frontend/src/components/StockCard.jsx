import { ratingColorVar } from '../utils/ratingStyles';
import './StockCard.css';

// A general-purpose card for showing one stock's headline numbers.
// Used on Category pages (listing several stocks) and could be reused
// anywhere else a compact "row" of stock info is needed.
//
// `subtitle` is optional context shown under the name (e.g. sector or
// market-cap label).
function StockCard({ symbol, name, price, rating, score, subtitle, onClick }) {
  return (
    <button type="button" className="stock-card" onClick={onClick}>
      <div className="stock-card-main">
        <div className="stock-card-symbol">{symbol}</div>
        {name && <div className="stock-card-name">{name}</div>}
        {subtitle && <div className="stock-card-subtitle">{subtitle}</div>}
      </div>

      <div className="stock-card-numbers">
        {price !== undefined && (
          <div className="stock-card-price">₹{price.toFixed(2)}</div>
        )}
        {rating && (
          <div className="stock-card-rating" style={{ color: ratingColorVar(rating) }}>
            {rating}
          </div>
        )}
        {score !== undefined && (
          <div className="stock-card-score">{score.toFixed(1)} / 10</div>
        )}
      </div>
    </button>
  );
}

export default StockCard;
