import { useState, useEffect } from 'react';
import Header from '../components/Header.jsx';
import SearchBar from '../components/SearchBar.jsx';
import MarketCapCard from '../components/MarketCapCard.jsx';
import { stocksData, marketCapCategories, sectors, searchableStocks } from '../data/mockData.js';

const API_BASE_URL = 'http://127.0.0.1:8000';

// The three category names ("Large Cap", "Mid Cap", "Small Cap") are a
// fixed, known taxonomy (AMFI/SEBI's own categories) - not something
// this app invents. We reuse mockData.js just for that ordered list of
// names, NOT for which stock represents each one live.
const MARKET_CAP_CATEGORY_NAMES = marketCapCategories.map((c) => c.category);

// Converts a GET /api/stocks/{symbol} response into just the fields
// MarketCapCard.jsx actually needs ({symbol, price, rating, score}) -
// the live list endpoint (GET /api/stocks) doesn't include these, so a
// second fetch per representative is needed to keep the card fully live.
function apiDataToCardStock(apiData) {
  return {
    symbol: apiData.symbol,
    price: apiData.current_price,
    rating: apiData.overall_rating,
    score: apiData.overall_score,
  };
}

// The home page.
//
// Search list: fetched live from GET /api/stocks (unchanged from before).
//
// Market Cap cards: now derived from the live stock list's
// market_cap_category field (AMFI classification, via the backend) -
// NOT the old hardcoded TCS/PERSISTENT/ROUTEMOBILE representatives. For
// each of the three tiers, we pick whichever live stock happens to come
// first in that tier as the "representative" (a simple, arbitrary choice
// - not a ranking algorithm) and fetch its full stats. A tier with zero
// live stocks (very possible - see the Market Cap milestone notes) shows
// a genuine empty state rather than fake data.
//
// mockData.js is used ONLY as a fallback if the live /api/stocks request
// fails outright - never to paper over a tier that's legitimately empty.
function Home({ onSelectStock, onSelectCategory }) {
  const [stocks, setStocks] = useState(searchableStocks);

  const [marketCapCards, setMarketCapCards] = useState(null);
  const [isMarketCapLoading, setIsMarketCapLoading] = useState(true);
  const [marketCapError, setMarketCapError] = useState(null);

  useEffect(() => {
    let cancelled = false;

    async function fetchStocks() {
      try {
        const response = await fetch(`${API_BASE_URL}/api/stocks`);

        if (!response.ok) {
          throw new Error(`API returned status ${response.status}`);
        }

        const data = await response.json();

        if (!cancelled) {
          setStocks(data);
        }
      } catch (error) {
        if (!cancelled) {
          console.error('Failed to fetch stock list from API:', error);
          setStocks(searchableStocks);
        }
      }
    }

    fetchStocks();

    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    let cancelled = false;

    async function fetchMarketCapCards() {
      setIsMarketCapLoading(true);
      setMarketCapError(null);

      try {
        const response = await fetch(`${API_BASE_URL}/api/stocks`);

        if (!response.ok) {
          throw new Error(`API returned status ${response.status}`);
        }

        const allStocks = await response.json();

        // Pick one representative symbol per tier - just the first live
        // stock we find in that category, or null if there are none.
        const representativeSymbols = MARKET_CAP_CATEGORY_NAMES.map((category) => {
          const match = allStocks.find((stock) => stock.market_cap_category === category);
          return { category, symbol: match?.symbol ?? null };
        });

        // Fetch full stats only for tiers that actually have a live
        // representative. Promise.allSettled so one bad fetch doesn't
        // blank out the other tiers.
        const detailResults = await Promise.allSettled(
          representativeSymbols.map(({ symbol }) =>
            symbol
              ? fetch(`${API_BASE_URL}/api/stocks/${symbol}`).then((res) => {
                  if (!res.ok) throw new Error(`API returned status ${res.status} for ${symbol}`);
                  return res.json();
                })
              : Promise.resolve(null)
          )
        );

        const cards = representativeSymbols.map(({ category }, index) => {
          const result = detailResults[index];
          const stock =
            result.status === 'fulfilled' && result.value
              ? apiDataToCardStock(result.value)
              : null;
          return { category, stock };
        });

        if (!cancelled) {
          setMarketCapCards(cards);
          setIsMarketCapLoading(false);
        }
      } catch (error) {
        if (!cancelled) {
          console.error('Failed to fetch live market-cap data:', error);
          setMarketCapError(
            "Couldn't reach the live stock list - showing saved demo data instead."
          );
          // Fall back to the ORIGINAL mock representatives, exactly as
          // before this milestone - only when the live request itself
          // failed, not just because a tier came back empty.
          const mockCards = marketCapCategories.map(({ category, representativeSymbol }) => ({
            category,
            stock: stocksData[representativeSymbol],
          }));
          setMarketCapCards(mockCards);
          setIsMarketCapLoading(false);
        }
      }
    }

    fetchMarketCapCards();

    return () => {
      cancelled = true;
    };
  }, []);

  return (
    <div className="page fade-in">
      <Header />

      <SearchBar stocks={stocks} onSelectStock={onSelectStock} />

      <div className="section-heading">Market Cap</div>

      {marketCapError && <p className="empty-state">{marketCapError}</p>}

      <div className="market-cap-grid">
        {isMarketCapLoading && <p className="empty-state">Loading market data...</p>}

        {!isMarketCapLoading &&
          marketCapCards.map(({ category, stock }) =>
            stock ? (
              <MarketCapCard
                key={category}
                category={category}
                stock={stock}
                onClick={() => onSelectCategory('marketCap', category)}
              />
            ) : (
              // Genuine empty state for a tier with no live stocks yet -
              // reuses the same card classes for consistent sizing/look
              // rather than inventing new styling.
              <button
                key={category}
                type="button"
                className="market-cap-card"
                onClick={() => onSelectCategory('marketCap', category)}
              >
                <div className="market-cap-label">{category}</div>
                <p className="empty-state">No live stocks in this category yet.</p>
              </button>
            )
          )}
      </div>

      <div className="section-heading">Sectors</div>
      <div className="sector-pills">
        {sectors.map((sector) => (
          <button
            key={sector}
            type="button"
            className="sector-pill"
            onClick={() => onSelectCategory('sector', sector)}
          >
            {sector}
          </button>
        ))}
      </div>
    </div>
  );
}

export default Home;
