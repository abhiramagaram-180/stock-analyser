import { useState, useEffect } from 'react';
import RatingSummary from '../components/RatingSummary.jsx';
import AnalysisSection from '../components/AnalysisSection.jsx';
import WarningList from '../components/WarningList.jsx';
import StockChart from '../components/StockChart.jsx';
import RoeComparisonChart from '../components/RoeComparisonChart.jsx';
import PeerTable from '../components/PeerTable.jsx';
import SectorComparison from '../components/SectorComparison.jsx';
import { ratingColorVar } from '../utils/ratingStyles';
import { stocksData, peerDataBySector, sectorAverages } from '../data/mockData.js';

const API_BASE_URL = 'http://127.0.0.1:8000';

// Rounds to 2 decimal places while keeping it a number (not a string),
// so existing JSX like {stock.technicalDetails.dma20} still just works.
function round2(value) {
  if (value === null || value === undefined) return value;
  return Math.round(value * 100) / 100;
}

// Converts one GET /api/stocks/{symbol} response into the flat shape
// PeerTable.jsx and RoeComparisonChart.jsx already expect:
// { symbol, name, price, pe, roe, debtEquity, revenueGrowth, earningsGrowth, dividendYield }
// Uses the exact same unit conversions as normalizeApiStock below (the
// backend returns roe/growth as raw fractions, e.g. 0.139 -> we show 13.9).
function apiDataToPeer(apiData) {
  return {
    symbol: apiData.symbol,
    name: apiData.name,
    price: apiData.current_price,
    pe: apiData.pe_ratio,
    roe: apiData.roe != null ? round2(apiData.roe * 100) : null,
    debtEquity: apiData.debt_to_equity,
    revenueGrowth: apiData.revenue_growth != null ? round2(apiData.revenue_growth * 100) : null,
    earningsGrowth: apiData.earnings_growth != null ? round2(apiData.earnings_growth * 100) : null,
    dividendYield: apiData.dividend_yield,
  };
}

// Average of whatever non-null numbers are present. Returns null if there
// are none, rather than NaN - so SectorComparison never has to deal with
// "NaN%" on screen.
function average(values) {
  const nums = values.filter((v) => v !== null && v !== undefined);
  if (nums.length === 0) return null;
  return round2(nums.reduce((sum, v) => sum + v, 0) / nums.length);
}

// Computes { pe, roe } sector averages from a live peer list - the same
// two fields SectorComparison currently reads from mockData.js's
// sectorAverages, just computed from whatever real peers exist instead
// of a hand-picked constant.
function computeSectorAverage(peers) {
  return {
    pe: average(peers.map((p) => p.pe)),
    roe: average(peers.map((p) => p.roe)),
  };
}

// ----------------------------------------------------------------------------
// normalizeApiStock
// ----------------------------------------------------------------------------
// This is the ONE place that knows about the API's flat, snake_case shape
// (current_price, overall_rating, technical_assessment, ...). It converts
// that into the same nested shape mockData.js already uses (stock.price,
// stock.rating, stock.summary.technical, stock.technicalDetails, ...) so
// every child component below (RatingSummary, AnalysisSection, etc.) can
// stay completely unchanged - they don't know or care whether the data
// underneath came from mockData.js or the live API.
//
// `mockStock` is passed in as a source for anything the API doesn't
// return yet (chartData, ratingReasons as a fallback, warnings as a
// fallback) plus display fields like marketCap that aren't part of this
// integration.
function normalizeApiStock(apiData, mockStock) {
  return {
    // name/sector come from the live API when available - mockStock is
    // only a fallback.
    name: apiData.name ?? mockStock?.name ?? apiData.symbol,
    sector: apiData.sector ?? mockStock?.sector,

    // marketCap is the CATEGORY LABEL ("Large Cap") the existing UI
    // displays ({stock.sector} · {stock.marketCap} below). Now live:
    // the API's market_cap_category comes from AMFI's official
    // classification (see api/main.py), looked up by NSE symbol - no
    // threshold math happens here in React. Falls back to mockData.js
    // only if the API omits it (e.g. this symbol isn't in AMFI's data
    // yet) or the request fails entirely.
    marketCap: apiData.market_cap_category ?? mockStock?.marketCap,

    // The raw rupee number from the backend (company_data.py's
    // "Market Cap" -> API's "market_cap"). A DIFFERENT concept from
    // marketCap above - this is the current/raw figure, not AMFI's
    // 6-month average, and not used for classification. Not rendered
    // anywhere yet - just plumbed through so it's available where
    // needed. mockData.js never had a raw number, so there's nothing
    // meaningful to fall back to beyond null.
    marketCapValue: apiData.market_cap ?? null,

    symbol: apiData.symbol,
    price: apiData.current_price,
    rating: apiData.overall_rating,
    score: apiData.overall_score,

    summary: {
      technical: apiData.technical_assessment,
      momentum: apiData.momentum_assessment,
      valuation: apiData.valuation_assessment,
      fundamentals: apiData.fundamentals_assessment,
    },

    technicalDetails: {
      dma20: round2(apiData.ma20),
      dma50: round2(apiData.ma50),
      // The API doesn't send these booleans directly, but we already have
      // everything needed to work them out on the frontend.
      aboveDma20: apiData.current_price > apiData.ma20,
      aboveDma50: apiData.current_price > apiData.ma50,
      trend: apiData.trend,
    },

    momentumDetails: {
      rsi: round2(apiData.rsi),
      // NOTE: the existing UI's "MACD" row expects a label like "Positive"/
      // "Negative" (see mockData.js), not the raw MACD number - so this
      // maps from macd_trend, not macd.
      macd: apiData.macd_trend,
    },

    valuationDetails: {
      pe: apiData.pe_ratio,
      assessment: apiData.valuation_assessment,
    },

    fundamentalDetails: {
      eps: apiData.eps,
      // company_data.py stores growth/ROE as raw fractions (0.139), but
      // the existing UI expects whole percentages (13.9) since it just
      // appends a "%" - so we convert here, once, in this one spot.
      revenueGrowth: round2(apiData.revenue_growth * 100),
      earningsGrowth: round2(apiData.earnings_growth * 100),
      roe: round2(apiData.roe * 100),
      debtEquity: apiData.debt_to_equity,
      dividendYield: apiData.dividend_yield,
    },

    // The API already returns "Why this rating" / warnings text, so prefer
    // those - but fall back to mock data if the API ever returns an empty
    // list (e.g. for a stock with no warnings to show).
    ratingReasons: apiData.reasons?.length ? apiData.reasons : mockStock?.ratingReasons,
    warnings: apiData.warnings?.length ? apiData.warnings : mockStock?.warnings,
  };
}

// The full detail page for one stock. `symbol` (e.g. "TCS") is passed in
// from App.jsx.
//
// This component fetches live data from the FastAPI backend:
//   - GET /api/stocks/{symbol}         -> main analysis
//   - GET /api/stocks/{symbol}/chart   -> price chart
//   - GET /api/stocks + GET /api/stocks/{symbol} for each -> peer comparison
// mockData.js is still used as a fallback wherever a live fetch fails, so
// the app keeps working even if the backend isn't running.
function StockDetail({ symbol, onBack }) {
  const mockStock = stocksData[symbol];

  const [stock, setStock] = useState(mockStock ?? null);
  const [isLoading, setIsLoading] = useState(true);
  const [errorMessage, setErrorMessage] = useState(null);

  // The price chart is fetched independently from GET /api/stocks/{symbol}/chart.
  // Starts out showing mock chart data until the real fetch resolves.
  const [chartData, setChartData] = useState(mockStock?.chartData ?? null);

  // Peer comparison (PeerTable + RoeComparisonChart + SectorComparison)
  // is fetched independently too, since it depends on knowing the stock's
  // LIVE sector first. Unlike chartData, we deliberately start these as
  // null (not the mock values) and gate rendering on isPeersLoading -
  // showing mock peers for a possibly-different live sector while we
  // wait would be actively misleading, not just "temporarily stale".
  const [peers, setPeers] = useState(null);
  const [sectorAvg, setSectorAvg] = useState(null);
  const [isPeersLoading, setIsPeersLoading] = useState(true);

  useEffect(() => {
    // No manual reset of isLoading/errorMessage here: App.jsx always fully
    // unmounts Home/Category and mounts a fresh StockDetail to view a
    // different symbol (see App.jsx), so this effect only ever runs once
    // per mount, when isLoading/errorMessage already hold their initial
    // values (true / null).

    // `cancelled` guards against setting state after the component has
    // moved on to a different symbol (or unmounted) before the fetch
    // finishes - a common React data-fetching gotcha.
    let cancelled = false;

    async function fetchStock() {
      try {
        const response = await fetch(`${API_BASE_URL}/api/stocks/${symbol}`);

        if (!response.ok) {
          throw new Error(`API returned status ${response.status}`);
        }

        const apiData = await response.json();

        if (!cancelled) {
          setStock(normalizeApiStock(apiData, mockStock));
          setIsLoading(false);
        }
      } catch (error) {
        if (!cancelled) {
          console.error('Failed to fetch stock data from API:', error);
          setErrorMessage(
            "Couldn't reach the live analysis API - showing saved demo data instead."
          );
          // Fall back to mock data so the prototype still works even if
          // the backend isn't running.
          setStock(mockStock ?? null);
          setIsLoading(false);
        }
      }
    }

    fetchStock();

    return () => {
      cancelled = true;
    };
  }, [symbol, mockStock]);

  useEffect(() => {
    let cancelled = false;

    async function fetchChart() {
      try {
        const response = await fetch(`${API_BASE_URL}/api/stocks/${symbol}/chart`);

        if (!response.ok) {
          throw new Error(`Chart API returned status ${response.status}`);
        }

        const chartJson = await response.json();

        if (!cancelled) {
          setChartData(chartJson);
        }
      } catch (error) {
        if (!cancelled) {
          console.error('Failed to fetch chart data from API:', error);
          // Quietly fall back to mock chart data - the main error banner
          // above already tells the person when live data isn't reachable,
          // so this doesn't need a second one.
          setChartData(mockStock?.chartData ?? null);
        }
      }
    }

    fetchChart();

    return () => {
      cancelled = true;
    };
  }, [symbol, mockStock]);

  useEffect(() => {
    // Wait until the main stock fetch has finished, so we know the LIVE
    // sector (not a possibly-different mock sector) before looking for
    // sector-mates. `stock` is read via closure below rather than added
    // to the dependency array, since we only want this to re-run when
    // loading settles for a (possibly new) symbol - not on every
    // in-between setStock call.
    if (isLoading || !stock) {
      return undefined;
    }

    // No manual reset of isPeersLoading here, for the same reason as the
    // main fetch effect above: this effect only runs once per mount (when
    // isLoading first settles to false), when isPeersLoading already holds
    // its initial value (true).

    let cancelled = false;

    async function fetchPeers() {
      const mockPeers = peerDataBySector[stock.sector];
      const mockAvg = sectorAverages[stock.sector];

      try {
        // Step 1: find which backend-supported stocks share this sector.
        // Reuses GET /api/stocks - no new endpoint, no duplicated logic.
        const listResponse = await fetch(`${API_BASE_URL}/api/stocks`);

        if (!listResponse.ok) {
          throw new Error(`API returned status ${listResponse.status}`);
        }

        const allStocks = await listResponse.json();
        const sectorSymbols = allStocks
          .filter((s) => s.sector === stock.sector)
          .map((s) => s.symbol);

        if (sectorSymbols.length === 0) {
          throw new Error(`No live peers found for sector "${stock.sector}".`);
        }

        // Step 2: fetch each peer's full analysis via the existing
        // per-stock endpoint (same one this page already uses for its
        // own data) - reused, not duplicated.
        //
        // Promise.allSettled (not Promise.all): if one peer's request
        // fails, the others that succeeded can still be shown live. We
        // only fall back entirely to mock data if ALL of them fail.
        const results = await Promise.allSettled(
          sectorSymbols.map((sym) =>
            fetch(`${API_BASE_URL}/api/stocks/${sym}`).then((res) => {
              if (!res.ok) {
                throw new Error(`API returned status ${res.status} for ${sym}`);
              }
              return res.json();
            })
          )
        );

        const livePeers = results
          .filter((result) => result.status === 'fulfilled')
          .map((result) => apiDataToPeer(result.value));

        const failedCount = results.filter((result) => result.status === 'rejected').length;
        if (failedCount > 0) {
          console.error(`${failedCount} of ${results.length} peer requests failed; showing the rest live.`);
        }

        if (livePeers.length === 0) {
          // Every single peer request failed - nothing live to show.
          throw new Error('All peer requests failed.');
        }

        if (!cancelled) {
          setPeers(livePeers);
          setSectorAvg(computeSectorAverage(livePeers));
          setIsPeersLoading(false);
        }
      } catch (error) {
        if (!cancelled) {
          console.error('Failed to fetch live peer data:', error);
          // Fall back to mock peer data entirely, same fallback
          // philosophy used everywhere else in this app.
          setPeers(mockPeers ?? null);
          setSectorAvg(mockAvg ?? null);
          setIsPeersLoading(false);
        }
      }
    }

    fetchPeers();

    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [symbol, isLoading]);

  if (isLoading) {
    return (
      <div className="page fade-in">
        <button type="button" className="back-button" onClick={onBack}>
          ← Back
        </button>
        <p className="empty-state">Loading...</p>
      </div>
    );
  }

  if (!stock) {
    return (
      <div className="page fade-in">
        <button type="button" className="back-button" onClick={onBack}>
          ← Back
        </button>
        {errorMessage && <p className="empty-state">{errorMessage}</p>}
        <p className="empty-state">Couldn't find data for "{symbol}".</p>
      </div>
    );
  }

  const hasFullAnalysis = stock.technicalDetails && stock.momentumDetails && stock.valuationDetails && stock.fundamentalDetails;

  return (
    <div className="page fade-in">
      <button type="button" className="back-button" onClick={onBack}>
        ← Back
      </button>

      {/* If the API request failed, we're showing mock data - say so clearly
          instead of pretending everything is live. */}
      {errorMessage && <p className="empty-state">{errorMessage}</p>}

      {/* ---------- Header: symbol, name, sector, price, rating ---------- */}
      <div className="detail-header">
        <h1 className="detail-symbol">{stock.symbol}</h1>
        <div className="detail-name">{stock.name}</div>
        <div className="detail-meta">
          {stock.sector} · {stock.marketCap}
        </div>

        <div className="detail-price">₹{stock.price.toFixed(2)}</div>

        <div className="detail-rating-row">
          <span className="detail-rating" style={{ color: ratingColorVar(stock.rating) }}>
            {stock.rating}
          </span>
          <span className="detail-score">{stock.score.toFixed(1)} / 10</span>
        </div>
      </div>

      {/* ---------- Compact 4-item summary ---------- */}
      {stock.summary && <RatingSummary summary={stock.summary} />}

      {/* ---------- Expandable analysis sections ---------- */}
      {hasFullAnalysis && (
        <div className="analysis-list">
          <AnalysisSection title="Technical" value={stock.summary.technical}>
            <div className="detail-row">
              <span>20 DMA</span>
              <span>₹{stock.technicalDetails.dma20}</span>
            </div>
            <div className="detail-row">
              <span>50 DMA</span>
              <span>₹{stock.technicalDetails.dma50}</span>
            </div>
            <div className="detail-row">
              <span>Price above 20 DMA</span>
              <span>{stock.technicalDetails.aboveDma20 ? '✓' : '✗'}</span>
            </div>
            <div className="detail-row">
              <span>Price above 50 DMA</span>
              <span>{stock.technicalDetails.aboveDma50 ? '✓' : '✗'}</span>
            </div>
            <div className="detail-row">
              <span>Overall trend</span>
              <span>{stock.technicalDetails.trend}</span>
            </div>
          </AnalysisSection>

          <AnalysisSection title="Momentum" value={stock.summary.momentum}>
            <div className="detail-row">
              <span>RSI</span>
              <span>{stock.momentumDetails.rsi}</span>
            </div>
            <div className="detail-row">
              <span>MACD</span>
              <span>{stock.momentumDetails.macd}</span>
            </div>
          </AnalysisSection>

          <AnalysisSection title="Valuation" value={stock.summary.valuation}>
            <div className="detail-row">
              <span>P/E</span>
              <span>{stock.valuationDetails.pe}</span>
            </div>
            <div className="detail-row">
              <span>Assessment</span>
              <span>{stock.valuationDetails.assessment}</span>
            </div>
          </AnalysisSection>

          <AnalysisSection title="Fundamentals" value={stock.summary.fundamentals}>
            <div className="detail-row">
              <span>EPS</span>
              <span>₹{stock.fundamentalDetails.eps}</span>
            </div>
            <div className="detail-row">
              <span>Revenue Growth</span>
              <span>{stock.fundamentalDetails.revenueGrowth}%</span>
            </div>
            <div className="detail-row">
              <span>Earnings Growth</span>
              <span>{stock.fundamentalDetails.earningsGrowth}%</span>
            </div>
            <div className="detail-row">
              <span>ROE</span>
              <span>{stock.fundamentalDetails.roe}%</span>
            </div>
            <div className="detail-row">
              <span>Debt/Equity</span>
              <span>{stock.fundamentalDetails.debtEquity}</span>
            </div>
            <div className="detail-row">
              <span>Dividend Yield</span>
              <span>{stock.fundamentalDetails.dividendYield}%</span>
            </div>
          </AnalysisSection>
        </div>
      )}

      {/* ---------- Why this rating / things to watch ---------- */}
      {stock.ratingReasons && (
        <WarningList title="Why This Rating?" items={stock.ratingReasons} variant="positive" />
      )}
      {stock.warnings && stock.warnings.length > 0 && (
        <WarningList title="Things To Watch" items={stock.warnings} variant="warning" />
      )}

      {/* ---------- Price chart ---------- */}
      {chartData && (
        <>
          <div className="section-heading">Price Chart</div>
          <StockChart chartData={chartData} />
        </>
      )}

      {/* ---------- Peer ROE chart + sortable peer table ---------- */}
      {!isPeersLoading && peers && peers.length > 1 && (
        <>
          <div className="section-heading">Peer ROE Comparison</div>
          <RoeComparisonChart peers={peers} activeSymbol={stock.symbol} />

          <div className="section-heading">{stock.sector} Peers</div>
          <PeerTable peers={peers} activeSymbol={stock.symbol} />
        </>
      )}

      {/* ---------- Sector comparison ---------- */}
      {!isPeersLoading && sectorAvg && stock.valuationDetails && stock.fundamentalDetails && (() => {
        // Only include a metric if both sides have a real number - avoids
        // showing "null%" if every live peer happened to be missing a field.
        const metrics = [
          { label: 'P/E', stockValue: stock.valuationDetails.pe, sectorAvg: sectorAvg.pe },
          { label: 'ROE', stockValue: stock.fundamentalDetails.roe, sectorAvg: sectorAvg.roe, unit: '%' },
        ].filter((m) => m.stockValue != null && m.sectorAvg != null);

        if (metrics.length === 0) {
          return null;
        }

        return (
          <>
            <div className="section-heading">Sector Comparison</div>
            <SectorComparison sector={stock.sector} metrics={metrics} />
          </>
        );
      })()}
    </div>
  );
}

export default StockDetail;
