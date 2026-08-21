import { useState, useRef } from 'react';
import './AnalysisSection.css';

// A reusable expand/collapse section used for Technical, Momentum,
// Valuation, and Fundamentals on the stock detail page.
//
// `title` - e.g. "Technical"
// `value` - the short label shown next to the title, e.g. "Strong"
// `children` - the detailed content revealed when expanded
//
// The expand animation is done by animating max-height from 0 to the
// content's actual measured height (`scrollHeight`), rather than jumping
// straight from display:none to display:block. That's what makes it feel
// smooth instead of abrupt.
function AnalysisSection({ title, value, children }) {
  const [isOpen, setIsOpen] = useState(false);
  const contentRef = useRef(null);

  const maxHeight = isOpen ? `${contentRef.current?.scrollHeight ?? 0}px` : '0px';

  return (
    <div className={`analysis-section ${isOpen ? 'open' : ''}`}>
      <button
        type="button"
        className="analysis-section-header"
        onClick={() => setIsOpen(!isOpen)}
        aria-expanded={isOpen}
      >
        <span className="analysis-section-title">{title}</span>
        <span className="analysis-section-right">
          <span className="analysis-section-value">{value}</span>
          <span className="analysis-section-chevron" aria-hidden="true">▾</span>
        </span>
      </button>

      <div
        className="analysis-section-content"
        style={{ maxHeight }}
        ref={contentRef}
      >
        <div className="analysis-section-inner">{children}</div>
      </div>
    </div>
  );
}

export default AnalysisSection;
