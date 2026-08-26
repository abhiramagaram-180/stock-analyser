import { formatNumber } from '../utils/format.js';
import './SectorComparison.css';

// `metrics` is an array like:
// [{ label: 'P/E', stockValue: 16.72, sectorAvg: 23.7 },
//  { label: 'ROE', stockValue: 47.74, sectorAvg: 26.41, unit: '%' }]
//
// Deliberately neutral wording: "above"/"below sector average" is a fact,
// whereas calling it good or bad is a judgement that belongs in the rating
// logic, not in a comparison row. A high P/E above the sector average is
// not automatically bad, and implying otherwise would be misleading.
function SectorComparison({ sector, metrics }) {
  if (!metrics || metrics.length === 0) return null;

  return (
    <div className="sector-comparison">
      <div className="sector-comparison-title">How this compares to {sector}</div>

      {metrics.map((metric) => {
        const isAbove = metric.stockValue > metric.sectorAvg;
        const unit = metric.unit || '';

        return (
          <div className="sector-comparison-row" key={metric.label}>
            <span className="sector-comparison-label">{metric.label}</span>

            <span className="sector-comparison-values">
              <span className="sector-comparison-stock">
                {formatNumber(metric.stockValue)}
                {unit}
              </span>
              <span className="sector-comparison-sep">
                vs sector avg {formatNumber(metric.sectorAvg)}
                {unit}
              </span>
            </span>

            <span className={`sector-comparison-badge ${isAbove ? 'above' : 'below'}`}>
              {isAbove ? 'Above average' : 'Below average'}
            </span>
          </div>
        );
      })}
    </div>
  );
}

export default SectorComparison;
