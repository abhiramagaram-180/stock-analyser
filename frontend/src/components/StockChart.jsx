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

// Shows the price line plus 20 DMA and 50 DMA lines for one stock.
// `chartData` looks like { "1M": [...], "6M": [...], "1Y": [...], "5Y": [...] }
// - one array of {date, price, dma20, dma50} points per time range.
//
// Clicking a range button just switches which array we hand to <LineChart>.
// No data fetching happens here - it's all already in mockData.js. Later,
// changing the range could trigger a real API call instead.
function StockChart({ chartData }) {
  const [range, setRange] = useState('1M');
  const points = chartData[range] || [];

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
    </div>
  );
}

export default StockChart;
