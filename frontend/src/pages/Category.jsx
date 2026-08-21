import { useState, useEffect } from 'react';
import StockCard from '../components/StockCard.jsx';
import { stocksData } from '../data/mockData.js';

const API_BASE_URL = 'http://127.0.0.1:8000';

// Builds the pieces StockCard needs directly from a live GET /api/stocks
// entry ({symbol, name, sector, market_cap, market_cap_category,
// current_price?}) - no mockData.js lookup involved. rating/score are
// simply left undefined, since the list endpoint deliberately doesn't
// run the full analysis pipeline to produce them (see api/main.py) -
// StockCard already omits those rows gracefully when undefined.
function liveStockToCardProps(stock) {
  // Join whichever of sector/category are actually present, rather than
  // showing "undefined · Large Cap" if one is missing (e.g. a stock not
  // yet in AMFI's classification data).
  const subtitleParts = [stock.sector, stock.market_cap_category].filter(Boolean);

  return {
    symbol: stock.symbol,
    name: stock.name,
    price: stock.current_price, // already omitted (not null) by the API when unavailable
    subtitle: subtitleParts.length > 0 ? subtitleParts.join(' · ') : undefined,
  };
}

// Shows every stock that matches a category - either a market-cap group
// ("Large Cap") or a sector ("Technology") depending on `type`.
//
// Both category types fetch the live stock list (GET /api/stocks) and
// filter that. Live results are rendered directly from what the API
// returned - NOT patched with mockData.js per card - so a genuinely new
// stock (real data, no matching mockData.js entry) displays correctly
// with whatever fields the API actually provides.
//
// mockData.js is used ONLY as a whole-page fallback if the live fetch
// itself fails - never to fill in gaps in a successful live response.
function Category({ type, value, onSelectStock, onBack }) {
  const mockMatches = Object.values(stocksData).filter((stock) =>
    type === 'marketCap' ? stock.marketCap === value : stock.sector === value
  );

  const [stocks, setStocks] = useState(mockMatches);
  const [isLive, setIsLive] = useState(false);
  const [errorMessage, setErrorMessage] = useState(null);

  useEffect(() => {
    let cancelled = false;

    async function fetchCategoryStocks() {
      try {
        const response = await fetch(`${API_BASE_URL}/api/stocks`);

        if (!response.ok) {
          throw new Error(`API returned status ${response.status}`);
        }

        const data = await response.json();

        const matches = data.filter((stock) =>
          type === 'marketCap' ? stock.market_cap_category === value : stock.sector === value
        );

        if (!cancelled) {
          // Can legitimately be empty - a real answer from the API, not
          // a failure, so shown as-is rather than falling back to mock.
          setStocks(matches);
          setIsLive(true);
        }
      } catch (error) {
        if (!cancelled) {
          console.error('Failed to fetch stock list from API:', error);
          setErrorMessage(
            "Couldn't reach the live stock list - showing saved demo data instead."
          );
          setStocks(mockMatches);
          setIsLive(false);
        }
      }
    }

    fetchCategoryStocks();

    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [type, value]);

  return (
    <div className="page fade-in">
      <button type="button" className="back-button" onClick={onBack}>
        ← Back
      </button>

      <h2 className="page-title">{value}</h2>

      {errorMessage && <p className="empty-state">{errorMessage}</p>}

      <div className="category-list">
        {stocks.length === 0 && (
          <p className="empty-state">No stocks found in this category yet.</p>
        )}

        {stocks.map((stock) => {
          // Mock-fallback entries (mockData.js's stocksData shape) already
          // have symbol/name/price/rating/score/sector/marketCap directly.
          // Live entries need mapping into the same StockCard props via
          // liveStockToCardProps - this is the ONLY place that distinction
          // matters; StockCard itself doesn't know or care which it got.
          const cardProps = isLive
            ? liveStockToCardProps(stock)
            : {
                symbol: stock.symbol,
                name: stock.name,
                price: stock.price,
                rating: stock.rating,
                score: stock.score,
                subtitle: `${stock.sector} · ${stock.marketCap}`,
              };

          return (
            <StockCard
              key={stock.symbol}
              {...cardProps}
              onClick={() => onSelectStock(stock.symbol)}
            />
          );
        })}
      </div>
    </div>
  );
}

export default Category;
