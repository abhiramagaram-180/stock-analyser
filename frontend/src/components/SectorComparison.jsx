import './SectorComparison.css';

// `metrics` is an array like:
// [{ label: 'P/E', stockValue: 17.24, sectorAvg: 21.5 }, { label: 'ROE', stockValue: 47.7, sectorAvg: 29.4, unit: '%' }]
//
// For each metric we just compare stockValue to sectorAvg and say
// "Above sector average" or "Below sector average" - kept as plain,
// beginner-friendly wording rather than a judgment call on whether
// that's good or bad (that nuance belongs in the rating logic, not here).
function SectorComparison({ sector, metrics }) {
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
                {metric.stockValue}
                {unit}
              </span>
              <span className="sector-comparison-sep">vs sector avg {metric.sectorAvg}{unit}</span>
            </span>

            <span className={`sector-comparison-badge ${isAbove ? 'above' : 'below'}`}>
              {isAbove ? 'Above sector average' : 'Below sector average'}
            </span>
          </div>
        );
      })}
    </div>
  );
}

export default SectorComparison;
