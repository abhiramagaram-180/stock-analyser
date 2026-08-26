import { useCallback, useEffect, useMemo, useState } from 'react';
import StockCard from '../components/StockCard.jsx';
import { EmptyState, ErrorState, LoadingSkeleton } from '../components/StateMessage.jsx';
import { fetchStocks } from '../api.js';

// Every stock in one category - either a market-cap tier ("Large Cap") or a
// sector ("Technology"), depending on `type`.
//
// Both cases filter the same live list. There is no mock-data fallback:
// showing demo stocks under a real category heading when the backend is
// down would misrepresent what the user actually owns data for.
function Category({ type, value, onSelectStock, onBack }) {
  const [stocks, setStocks] = useState(null);
  const [error, setError] = useState(null);
  const [reloadToken, setReloadToken] = useState(0);

  const reload = useCallback(() => setReloadToken((token) => token + 1), []);

  useEffect(() => {
    const controller = new AbortController();

    fetchStocks({ signal: controller.signal })
      .then((data) => {
        setStocks(data);
        setError(null);
      })
      .catch((fetchError) => {
        if (fetchError.name === 'AbortError') return;
        setError(fetchError);
        setStocks(null);
      });

    return () => controller.abort();
  }, [reloadToken]);

  const matches = useMemo(() => {
    if (!stocks) return [];
    return stocks.filter((stock) =>
      type === 'marketCap'
        ? stock.market_cap_category === value
        : stock.sector === value
    );
  }, [stocks, type, value]);

  const isLoading = !stocks && !error;

  return (
    <div className="page fade-in">
      <button type="button" className="back-button" onClick={onBack}>
        ← Back
      </button>

      <h2 className="page-title">{value}</h2>

      {isLoading && <LoadingSkeleton rows={4} height={72} />}

      {error && (
        <ErrorState
          title="Couldn't load this category"
          message={error.message}
          onRetry={reload}
        />
      )}

      {!isLoading && !error && matches.length === 0 && (
        <EmptyState
          title={`No stocks in ${value} yet.`}
          hint={
            type === 'marketCap'
              ? 'Market-cap tiers come from AMFI’s official classification. Add a stock in this tier with: python manage_stocks.py add SYMBOL'
              : 'Add a stock in this sector with: python manage_stocks.py add SYMBOL'
          }
        />
      )}

      {!error && matches.length > 0 && (
        <div className="category-list">
          {matches.map((stock) => {
            // Only join the parts that exist, so a stock missing a sector or
            // an AMFI category never renders "undefined · Large Cap".
            const subtitle = [stock.sector, stock.market_cap_category]
              .filter(Boolean)
              .join(' · ');

            return (
              <StockCard
                key={stock.symbol}
                symbol={stock.symbol}
                name={stock.name}
                price={stock.current_price}
                subtitle={subtitle || undefined}
                onClick={() => onSelectStock(stock.symbol)}
              />
            );
          })}
        </div>
      )}
    </div>
  );
}

export default Category;
