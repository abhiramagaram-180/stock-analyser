import { useState } from 'react';
import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  Tooltip,
  Legend,
  CartesianGrid,
  ResponsiveContainer,
} from 'recharts';
import './StockChart.css';

const RANGES = ['1M', '6M', '1Y', '5Y'];

// How many days each range button nominally represents. Used only to
// detect when the stored history is SHORTER than what a range implies -
// see the "capped" note below.
const RANGE_NOMINAL_DAYS = { '1M': 30, '6M': 182, '1Y': 365, '5Y': 1825 };

const MS_PER_DAY = 1000 * 60 * 60 * 24;

// Shows the price line plus 20 DMA and 50 DMA lines for one stock.
// `chartData` looks like { "1M": [...], "6M": [...], "1Y": [...], "5Y": [...] }
// - one array of {date, price, dma20, dma50} points per time range.
//
// Clicking a range button just switches which array we hand to <LineChart>.
// No fetching happens here: the backend returns all four ranges in one
// response, so switching between them is instant and costs no extra
// requests. If ranges ever grow to include decades of data, this is the
// place that would switch to fetching per range instead.
function StockChart({ chartData }) {
  const [range, setRange] = useState('1M');
  const points = chartData?.[range] || [];

  // A range can legitimately be empty (a recently-listed stock has no 5Y
  // history), so say so rather than rendering an empty set of axes that
  // looks like a rendering bug.
  const isEmpty = points.length === 0;

  // The backend never fabricates data: if you click "5Y" but only 2 years
  // are actually stored, it just returns those 2 years rather than an
  // error - which is correct, but silently rendering that under a "5Y"
  // label would look like 5 years of history when it isn't. This compares
  // the actual span of dates returned against what the range implies, and
  // surfaces the gap rather than hiding it.
  let cappedNote = null;
  if (!isEmpty) {
    const firstDate = new Date(points[0].date);
    const lastDate = new Date(points[points.length - 1].date);
    const actualSpanDays = (lastDate - firstDate) / MS_PER_DAY;
    const nominalDays = RANGE_NOMINAL_DAYS[range];

    // 90% tolerance: a stock with slightly fewer trading days than the
    // calendar range (holidays, weekends) shouldn't trigger a false note.
    if (actualSpanDays < nominalDays * 0.9) {
      const actualYears = actualSpanDays / 365;
      cappedNote =
        actualYears >= 1
          ? `Showing all available history (~${actualYears.toFixed(1)} years) - full ${range} not yet available for this stock.`
          : `Showing all available history (~${Math.round(actualSpanDays)} days) - full ${range} not yet available for this stock.`;
    }
  }

  return (
    <div className="stock-chart">
      <div className="stock-chart-controls">
        {RANGES.map((r) => (
          <button
            key={r}
            type="button"
            className={`stock-chart-range-btn ${r === range ? 'active' : ''}`}
            onClick={() => setRange(r)}
          >
            {r}
          </button>
        ))}
      </div>

      {isEmpty && (
        <p className="empty-state stock-chart-empty">
          No price history available for this range.
        </p>
      )}

      {cappedNote && <p className="stock-chart-capped-note">{cappedNote}</p>}

      {!isEmpty && (
      <ResponsiveContainer width="100%" height={280}>
        <LineChart data={points} margin={{ top: 8, right: 8, left: -12, bottom: 0 }}>
          <CartesianGrid stroke="var(--border)" vertical={false} />
          <XAxis
            dataKey="date"
            stroke="var(--text-tertiary)"
            tickLine={false}
            axisLine={false}
            fontSize={11}
            minTickGap={40}
          />
          <YAxis
            stroke="var(--text-tertiary)"
            tickLine={false}
            axisLine={false}
            fontSize={11}
            domain={['auto', 'auto']}
          />
          <Tooltip
            contentStyle={{
              background: 'var(--bg-elevated)',
              border: '1px solid var(--border)',
              borderRadius: 8,
              fontSize: 12,
            }}
            labelStyle={{ color: 'var(--text-secondary)' }}
          />
          <Legend wrapperStyle={{ fontSize: 12, color: 'var(--text-secondary)' }} />
          <Line type="monotone" dataKey="price" name="Price" stroke="var(--accent-blue)" dot={false} strokeWidth={2} />
          <Line type="monotone" dataKey="dma20" name="20 DMA" stroke="var(--accent-green)" dot={false} strokeWidth={1.5} />
          <Line type="monotone" dataKey="dma50" name="50 DMA" stroke="var(--accent-amber)" dot={false} strokeWidth={1.5} />
        </LineChart>
      </ResponsiveContainer>
      )}
    </div>
  );
}

export default StockChart;
