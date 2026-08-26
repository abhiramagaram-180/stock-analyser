import { useCallback, useEffect, useMemo, useState } from 'react';
import Header from '../components/Header.jsx';
import SearchBar from '../components/SearchBar.jsx';
import MarketCapCard from '../components/MarketCapCard.jsx';
import { ErrorState, LoadingSkeleton } from '../components/StateMessage.jsx';
import { fetchStocks } from '../api.js';

// The three market-cap tiers, in the order AMFI/SEBI defines them. This is
// a fixed regulatory taxonomy, not data - which is why it's a constant here
// rather than something derived from whatever stocks happen to be loaded.
const MARKET_CAP_TIERS = ['Large Cap', 'Mid Cap', 'Small Cap'];

// The home page.
//
// PERFORMANCE NOTE: this page previously made FIVE network requests on
// load - it fetched /api/stocks twice (two separate effects each doing the
// same call), then ran a full analysis request for one "representative"
// stock in each of the three market-cap tiers, purely to print a price and
// a rating on the cards.
//
// It now makes exactly ONE request. The cards show how many stocks are in
// each tier, which is both more useful than an arbitrarily-chosen
// representative and free to compute from the list we already have. That
// matters as the universe grows: this page's cost no longer scales with
// the number of stocks.
function Home({ onSelectStock, onSelectCategory }) {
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
        // No mock-data fallback any more. Silently swapping in demo numbers
        // meant the user could be looking at fabricated prices without
        // knowing - the worst possible failure mode for a tool used to make
        // investment decisions. An honest error is better.
        setError(fetchError);
        setStocks(null);
      });

    return () => controller.abort();
  }, [reloadToken]);

  // Counts per tier, derived from the single list we already fetched.
  const tierCounts = useMemo(() => {
    if (!stocks) return {};
    return stocks.reduce((counts, stock) => {
      const tier = stock.market_cap_category;
      if (tier) counts[tier] = (counts[tier] || 0) + 1;
      return counts;
    }, {});
  }, [stocks]);

  // Sectors come from the live data, NOT a hardcoded list. The old
  // hardcoded list ("Automobile", "Consumer", ...) didn't match the sector
  // names the data actually uses ("Consumer Cyclical", "Consumer
  // Defensive"), so two real stocks were unreachable through the sector
  // pills. Deriving them means a pill can never point at an empty sector,
  // and a newly-added stock in a brand-new sector appears automatically.
  const sectors = useMemo(() => {
    if (!stocks) return [];
    const counts = new Map();
    for (const stock of stocks) {
      if (stock.sector) counts.set(stock.sector, (counts.get(stock.sector) || 0) + 1);
    }
    return [...counts.entries()]
      .sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]))
      .map(([sector, count]) => ({ sector, count }));
  }, [stocks]);

  const isLoading = !stocks && !error;

  return (
    <div className="page fade-in">
      <Header />

      <SearchBar stocks={stocks || []} onSelectStock={onSelectStock} />

      {error && (
        <div style={{ marginTop: 'var(--space-5)' }}>
          <ErrorState
            title="Couldn't load your stocks"
            message={error.message}
            onRetry={reload}
          />
        </div>
      )}

      {!error && (
        <>
          <div className="section-heading">Market Cap</div>

          {isLoading ? (
            <div className="market-cap-grid">
              <LoadingSkeleton rows={3} height={120} />
            </div>
          ) : (
            <div className="market-cap-grid">
              {MARKET_CAP_TIERS.map((tier) => (
                <MarketCapCard
                  key={tier}
                  category={tier}
                  count={tierCounts[tier] || 0}
                  onClick={() => onSelectCategory('marketCap', tier)}
                />
              ))}
            </div>
          )}

          <div className="section-heading">Sectors</div>

          {isLoading && <LoadingSkeleton rows={1} height={40} />}

          {!isLoading && sectors.length === 0 && (
            <p className="empty-state">
              No sectors yet. Add a stock with{' '}
              <code>python manage_stocks.py add TCS</code>.
            </p>
          )}

          <div className="sector-pills">
            {sectors.map(({ sector, count }) => (
              <button
                key={sector}
                type="button"
                className="sector-pill"
                onClick={() => onSelectCategory('sector', sector)}
              >
                {sector}
                <span className="sector-pill-count">{count}</span>
              </button>
            ))}
          </div>
        </>
      )}
    </div>
  );
}

export default Home;
