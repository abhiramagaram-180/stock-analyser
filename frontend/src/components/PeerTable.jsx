import { useState } from 'react';
import './PeerTable.css';

// Column definitions live in one array, used both for the header row and
// for rendering each cell. This is what lets the table stay generic -
// there's only ONE table markup, and sorting/formatting is data-driven
// instead of hard-coded per column.
const COLUMNS = [
  { key: 'name', label: 'Company' },
  { key: 'price', label: 'Current Price', format: (v) => `₹${v.toFixed(2)}` },
  { key: 'pe', label: 'P/E' },
  { key: 'roe', label: 'ROE', format: (v) => `${v}%` },
  { key: 'debtEquity', label: 'Debt/Equity' },
  { key: 'revenueGrowth', label: 'Revenue Growth', format: (v) => `${v}%` },
  { key: 'earningsGrowth', label: 'Earnings Growth', format: (v) => `${v}%` },
  { key: 'dividendYield', label: 'Dividend Yield', format: (v) => `${v}%` },
];

// `peers` is an array of objects like:
// { symbol, name, price, pe, roe, debtEquity, revenueGrowth, earningsGrowth, dividendYield }
function PeerTable({ peers, activeSymbol }) {
  // sortKey = which column we're sorted by right now (or null = original order)
  // sortAsc = ascending (true) or descending (false)
  const [sortKey, setSortKey] = useState(null);
  const [sortAsc, setSortAsc] = useState(true);

  function handleHeaderClick(key) {
    if (sortKey === key) {
      setSortAsc(!sortAsc);
    } else {
      setSortKey(key);
      setSortAsc(true);
    }
  }

  // Sort a COPY of the array ([...peers]) so we never mutate the original
  // data coming from mockData.js.
  const sortedPeers = [...peers].sort((a, b) => {
    if (!sortKey) return 0;
    const aVal = a[sortKey];
    const bVal = b[sortKey];
    if (aVal == null) return 1;
    if (bVal == null) return -1;
    if (typeof aVal === 'string') {
      return sortAsc ? aVal.localeCompare(bVal) : bVal.localeCompare(aVal);
    }
    return sortAsc ? aVal - bVal : bVal - aVal;
  });

  return (
    <div className="peer-table-wrapper">
      <table className="peer-table">
        <thead>
          <tr>
            {COLUMNS.map((col) => (
              <th key={col.key}>
                <button
                  type="button"
                  className="peer-table-sort-btn"
                  onClick={() => handleHeaderClick(col.key)}
                >
                  {col.label}
                  {sortKey === col.key && (
                    <span className="peer-table-sort-arrow">{sortAsc ? ' ▲' : ' ▼'}</span>
                  )}
                </button>
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {sortedPeers.map((peer) => (
            <tr
              key={peer.symbol}
              className={peer.symbol === activeSymbol ? 'peer-table-active-row' : ''}
            >
              {COLUMNS.map((col) => {
                const value = peer[col.key];
                let display;
                if (col.key === 'name') {
                  display = `${peer.symbol} · ${peer.name}`;
                } else if (value == null) {
                  display = '—';
                } else {
                  display = col.format ? col.format(value) : value;
                }
                return <td key={col.key}>{display}</td>;
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export default PeerTable;
