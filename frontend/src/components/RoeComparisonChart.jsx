import { BarChart, Bar, Cell, XAxis, YAxis, Tooltip, CartesianGrid, ResponsiveContainer } from 'recharts';
import './RoeComparisonChart.css';

// A small bar chart comparing Return on Equity (ROE) across peer companies.
// `peers` is an array like [{ symbol: 'TCS', roe: 47.7 }, ...].
// The current stock's bar is highlighted in a different color so it's
// easy to spot among its peers.
function RoeComparisonChart({ peers, activeSymbol }) {
  const data = peers
    .filter((p) => p.roe !== null && p.roe !== undefined)
    .map((p) => ({ symbol: p.symbol, roe: p.roe }));

  return (
    <div className="roe-chart">
      <ResponsiveContainer width="100%" height={200}>
        <BarChart data={data} margin={{ top: 8, right: 8, left: -12, bottom: 0 }}>
          <CartesianGrid stroke="var(--border)" vertical={false} />
          <XAxis dataKey="symbol" stroke="var(--text-tertiary)" tickLine={false} axisLine={false} fontSize={12} />
          <YAxis stroke="var(--text-tertiary)" tickLine={false} axisLine={false} fontSize={12} unit="%" />
          <Tooltip
            contentStyle={{
              background: 'var(--bg-elevated)',
              border: '1px solid var(--border)',
              borderRadius: 8,
              fontSize: 12,
            }}
            formatter={(value) => [`${value}%`, 'ROE']}
          />
          <Bar dataKey="roe" radius={[4, 4, 0, 0]}>
            {data.map((entry) => (
              <Cell
                key={entry.symbol}
                fill={entry.symbol === activeSymbol ? 'var(--accent-green)' : 'var(--accent-blue)'}
              />
            ))}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

export default RoeComparisonChart;
