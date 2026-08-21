import { ratingColorVar } from '../utils/ratingStyles';
import './MarketCapCard.css';

// One of the three big cards on the home page (Large Cap / Mid Cap / Small
// Cap). Shows a representative company for that category. Clicking it will
// eventually take the user to a full list of stocks in that category.
function MarketCapCard({ category, stock, onClick }) {
  return (
    <button type="button" className="market-cap-card" onClick={onClick}>
      <div className="market-cap-label">{category}</div>

      <div className="market-cap-symbol">{stock.symbol}</div>
      <div className="market-cap-price">₹{stock.price.toFixed(2)}</div>

      <div className="market-cap-footer">
        <span
          className="market-cap-rating"
          style={{ color: ratingColorVar(stock.rating) }}
        >
          {stock.rating}
        </span>
        <span className="market-cap-score">{stock.score.toFixed(1)} / 10</span>
      </div>
    </button>
  );
}

export default MarketCapCard;
