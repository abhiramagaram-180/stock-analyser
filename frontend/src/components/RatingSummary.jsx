import './RatingSummary.css';

// Compact summary row shown near the top of the stock detail page:
// Technical / Momentum / Valuation / Fundamentals, each with one short word.
// `summary` is an object like { technical: 'Strong', momentum: 'Positive', ... }
function RatingSummary({ summary }) {
  const items = [
    { label: 'Technical', value: summary.technical },
    { label: 'Momentum', value: summary.momentum },
    { label: 'Valuation', value: summary.valuation },
    { label: 'Fundamentals', value: summary.fundamentals },
  ];

  return (
    <div className="rating-summary">
      {items.map((item) => (
        <div className="rating-summary-item" key={item.label}>
          <div className="rating-summary-label">{item.label}</div>
          <div className="rating-summary-value">{item.value}</div>
        </div>
      ))}
    </div>
  );
}

export default RatingSummary;
