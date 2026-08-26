import { useCallback, useEffect, useState } from 'react';
import RatingSummary from '../components/RatingSummary.jsx';
import AnalysisSection from '../components/AnalysisSection.jsx';
import WarningList from '../components/WarningList.jsx';
import StockChart from '../components/StockChart.jsx';
import RoeComparisonChart from '../components/RoeComparisonChart.jsx';
import PeerTable from '../components/PeerTable.jsx';
import SectorComparison from '../components/SectorComparison.jsx';
import { EmptyState, ErrorState, LoadingSkeleton } from '../components/StateMessage.jsx';
import { ratingColorVar, isRealRating } from '../utils/ratingStyles';
import {
  EMPTY,
  formatCurrency,
  formatDate,
  formatMarketCap,
  formatNumber,
  formatPercent,
} from '../utils/format.js';
import { fetchStockAnalysis, fetchStockChart, fetchStockPeers } from '../api.js';

// The full detail page for one stock.
//
// Three independent requests run in parallel, each rendering as soon as it
// lands rather than blocking the others:
//
//   /api/stocks/{symbol}        -> the analysis (drives the whole page)
//   /api/stocks/{symbol}/chart  -> the price chart
//   /api/stocks/{symbol}/peers  -> peers + sector averages
//
// The peers request used to be an N+1: fetch the whole stock list, filter
// by sector, then fetch a full analysis for every peer - roughly four extra
// round trips for a three-stock sector, and far worse in a big one. The
// backend now computes all of it in a single endpoint from data it has
// already cached, so this is one request no matter how large the sector is.
//
// There is no mock-data fallback anywhere on this page. If a fetch fails,
// the page says so.
function StockDetail({ symbol, onBack }) {
  const [stock, setStock] = useState(null);
  const [stockError, setStockError] = useState(null);

  const [chartData, setChartData] = useState(null);
  const [chartError, setChartError] = useState(null);

  const [peerData, setPeerData] = useState(null);
  const [peerError, setPeerError] = useState(null);

  const [reloadToken, setReloadToken] = useState(0);
  const reload = useCallback(() => setReloadToken((token) => token + 1), []);

  useEffect(() => {
    const controller = new AbortController();
    const options = { signal: controller.signal };

    // Reset is not needed here: App.jsx mounts a fresh StockDetail for each
    // symbol, so state always starts at its initial values.
    fetchStockAnalysis(symbol, options)
      .then((data) => {
        setStock(data);
        setStockError(null);
      })
      .catch((error) => {
        if (error.name === 'AbortError') return;
        setStockError(error);
      });

    fetchStockChart(symbol, options)
      .then((data) => {
        setChartData(data);
        setChartError(null);
      })
      .catch((error) => {
        if (error.name === 'AbortError') return;
        setChartError(error);
      });

    fetchStockPeers(symbol, options)
      .then((data) => {
        setPeerData(data);
        setPeerError(null);
      })
      .catch((error) => {
        if (error.name === 'AbortError') return;
        setPeerError(error);
      });

    return () => controller.abort();
  }, [symbol, reloadToken]);

  const isLoading = !stock && !stockError;

  if (isLoading) {
    return (
      <div className="page fade-in">
        <button type="button" className="back-button" onClick={onBack}>
          ← Back
        </button>
        <LoadingSkeleton rows={5} height={80} />
      </div>
    );
  }

  if (stockError) {
    const notFound = stockError.status === 404;
    return (
      <div className="page fade-in">
        <button type="button" className="back-button" onClick={onBack}>
          ← Back
        </button>
        {notFound ? (
          <EmptyState
            title={`No data for “${symbol}” yet.`}
            hint={`Add it with: python manage_stocks.py add ${symbol}`}
          />
        ) : (
          <ErrorState
            title={`Couldn't load ${symbol}`}
            message={stockError.message}
            onRetry={reload}
          />
        )}
      </div>
    );
  }

  const peers = peerData?.peers ?? [];
  const sectorAvg = peerData?.sector_average ?? null;
  const showRatingScore = isRealRating(stock.overall_rating);

  // Below this, the score is built on less than half the analysis, so the
  // page says so rather than presenting it as a settled verdict.
  const lowConfidence = stock.confidence !== null && stock.confidence < 1;

  const summary = {
    technical: stock.technical_assessment,
    momentum: stock.momentum_assessment,
    valuation: stock.valuation_assessment,
    fundamentals: stock.fundamentals_assessment,
  };

  return (
    <div className="page fade-in">
      <button type="button" className="back-button" onClick={onBack}>
        ← Back
      </button>

      {/* ---------- Header ---------- */}
      <div className="detail-header">
        <h1 className="detail-symbol">{stock.symbol}</h1>
        <div className="detail-name">{stock.name}</div>
        <div className="detail-meta">
          {[stock.sector, stock.market_cap_category].filter(Boolean).join(' · ') || EMPTY}
        </div>

        <div className="detail-price">{formatCurrency(stock.current_price)}</div>

        <div className="detail-rating-row">
          <span className="detail-rating" style={{ color: ratingColorVar(stock.overall_rating) }}>
            {stock.overall_rating}
          </span>
          {/* Hidden for "Insufficient Data" - printing a number next to it
              would imply a confidence the data doesn't support. */}
          {showRatingScore && (
            <span className="detail-score">{formatNumber(stock.overall_score, 1)} / 10</span>
          )}
        </div>

        {/* Always say when the data is from, so the user is never guessing
            whether they're looking at today's numbers or last month's. */}
        <div className="detail-asof">
          Data as of {formatDate(stock.as_of)} · {stock.history_days} trading days
        </div>
      </div>

      {lowConfidence && (
        <div className="detail-confidence-note">
          Some data was unavailable for this stock, so parts of the analysis below
          are incomplete.
        </div>
      )}

      {/* ---------- Summary ---------- */}
      <RatingSummary summary={summary} />

      {/* ---------- Expandable analysis ---------- */}
      <div className="analysis-list">
        <AnalysisSection title="Technical" value={stock.technical_assessment}>
          <div className="detail-row">
            <span>20 DMA</span>
            <span>{formatCurrency(stock.ma20)}</span>
          </div>
          <div className="detail-row">
            <span>50 DMA</span>
            <span>{formatCurrency(stock.ma50)}</span>
          </div>
          <div className="detail-row">
            <span>Price above 20 DMA</span>
            <span>
              {stock.ma20 == null ? EMPTY : stock.current_price > stock.ma20 ? '✓' : '✗'}
            </span>
          </div>
          <div className="detail-row">
            <span>Price above 50 DMA</span>
            <span>
              {stock.ma50 == null ? EMPTY : stock.current_price > stock.ma50 ? '✓' : '✗'}
            </span>
          </div>
          <div className="detail-row">
            <span>Overall trend</span>
            <span>{stock.trend}</span>
          </div>
        </AnalysisSection>

        <AnalysisSection title="Momentum" value={stock.momentum_assessment}>
          <div className="detail-row">
            <span>RSI</span>
            <span>{formatNumber(stock.rsi)}</span>
          </div>
          <div className="detail-row">
            <span>MACD</span>
            <span>{stock.macd_trend}</span>
          </div>
        </AnalysisSection>

        <AnalysisSection title="Valuation" value={stock.valuation_assessment}>
          <div className="detail-row">
            <span>P/E</span>
            <span>{formatNumber(stock.pe_ratio)}</span>
          </div>
          <div className="detail-row">
            <span>Market cap</span>
            <span>{formatMarketCap(stock.market_cap)}</span>
          </div>
          <div className="detail-row">
            <span>52-week range</span>
            <span>
              {stock.week_52_low == null && stock.week_52_high == null
                ? EMPTY
                : `${formatCurrency(stock.week_52_low)} – ${formatCurrency(stock.week_52_high)}`}
            </span>
          </div>
          <div className="detail-row">
            <span>Position in range</span>
            <span>{stock.price_position_assessment}</span>
          </div>
        </AnalysisSection>

        <AnalysisSection title="Fundamentals" value={stock.fundamentals_assessment}>
          <div className="detail-row">
            <span>EPS</span>
            <span>{formatCurrency(stock.eps)}</span>
          </div>
          <div className="detail-row">
            <span>Revenue growth</span>
            <span>
              {stock.revenue_growth == null ? EMPTY : formatPercent(stock.revenue_growth * 100)}
            </span>
          </div>
          <div className="detail-row">
            <span>Earnings growth</span>
            <span>
              {stock.earnings_growth == null ? EMPTY : formatPercent(stock.earnings_growth * 100)}
            </span>
          </div>
          <div className="detail-row">
            <span>ROE</span>
            <span>{stock.roe == null ? EMPTY : formatPercent(stock.roe * 100)}</span>
          </div>
          <div className="detail-row">
            <span>Debt/Equity</span>
            <span>{formatNumber(stock.debt_to_equity)}</span>
          </div>
          <div className="detail-row">
            <span>Dividend yield</span>
            <span>{formatPercent(stock.dividend_yield, 2)}</span>
          </div>
        </AnalysisSection>
      </div>

      {/* ---------- Reasons / warnings ---------- */}
      {stock.reasons?.length > 0 && (
        <WarningList title="Why This Rating?" items={stock.reasons} variant="positive" />
      )}
      {stock.warnings?.length > 0 && (
        <WarningList title="Things To Watch" items={stock.warnings} variant="warning" />
      )}

      {/* ---------- Chart ---------- */}
      <div className="section-heading">Price Chart</div>
      {chartError && (
        <ErrorState title="Chart unavailable" message={chartError.message} onRetry={reload} />
      )}
      {!chartError && !chartData && <LoadingSkeleton rows={1} height={280} />}
      {!chartError && chartData && <StockChart chartData={chartData} />}

      {/* ---------- Peers ---------- */}
      <div className="section-heading">Sector Comparison</div>

      {peerError && (
        <ErrorState title="Peer data unavailable" message={peerError.message} onRetry={reload} />
      )}

      {!peerError && !peerData && <LoadingSkeleton rows={2} height={120} />}

      {/* A stock with no sector, or the only stock in its sector, genuinely
          has nothing to compare against - that's explained rather than
          silently rendering nothing. */}
      {!peerError && peerData && peers.length <= 1 && (
        <EmptyState
          title={
            peerData.sector
              ? `${stock.symbol} is the only ${peerData.sector} stock you're tracking.`
              : 'No sector information available for this stock.'
          }
          hint={
            peerData.sector
              ? 'Add another stock in the same sector to compare them side by side.'
              : undefined
          }
        />
      )}

      {!peerError && peers.length > 1 && (
        <>
          <RoeComparisonChart peers={peers} activeSymbol={stock.symbol} />
          <PeerTable peers={peers} activeSymbol={stock.symbol} />

          {sectorAvg && (
            <SectorComparison
              sector={peerData.sector}
              metrics={[
                { label: 'P/E', stockValue: stock.pe_ratio, sectorAvg: sectorAvg.pe },
                {
                  label: 'ROE',
                  stockValue: stock.roe == null ? null : Number((stock.roe * 100).toFixed(2)),
                  sectorAvg: sectorAvg.roe,
                  unit: '%',
                },
              ].filter((metric) => metric.stockValue != null && metric.sectorAvg != null)}
            />
          )}
        </>
      )}
    </div>
  );
}

export default StockDetail;
