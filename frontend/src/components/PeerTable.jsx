import { useState } from 'react';
import { EMPTY, formatCurrency, formatNumber, formatPercent } from '../utils/format.js';
import './PeerTable.css';

// Column definitions live in one array, used for both the header row and
// the cells. That's what keeps the table generic: one piece of markup, with
// sorting and formatting driven by data rather than hardcoded per column.
//
// Keys are the snake_case names the /peers endpoint returns. Every column
// now has an explicit formatter - previously P/E and Debt/Equity had none,
// so raw API floats reached the screen as "16.723576".
const COLUMNS = [
  { key: 'name', label: 'Company' },
  { key: 'price', label: 'Price', format: (v) => formatCurrency(v) },
  { key: 'pe', label: 'P/E', format: (v) => formatNumber(v) },
  { key: 'roe', label: 'ROE', format: (v) => formatPercent(v) },
  { key: 'debt_equity', label: 'Debt/Equity', format: (v) => formatNumber(v) },
  { key: 'revenue_growth', label: 'Rev. Growth', format: (v) => formatPercent(v) },
  { key: 'earnings_growth', label: 'Earn. Growth', format: (v) => formatPercent(v) },
  { key: 'dividend_yield', label: 'Div. Yield', format: (v) => formatPercent(v, 2) },
];

function PeerTable({ peers, activeSymbol }) {
  // sortKey = the column we're sorted by (null = the order the API returned)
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

  // Sort a copy so the caller's array is never mutated. Missing values are
  // always pushed to the bottom regardless of sort direction - a stock with
  // no ROE shouldn't top the "highest ROE" ordering just because null
  // happens to compare low.
  const sortedPeers = [...peers].sort((a, b) => {
    if (!sortKey) return 0;

    const aVal = a[sortKey];
    const bVal = b[sortKey];

    if (aVal == null && bVal == null) return 0;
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
              <th key={col.key} aria-sort={
                sortKey === col.key ? (sortAsc ? 'ascending' : 'descending') : 'none'
              }>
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
                  display = (
                    <>
                      <span className="peer-table-symbol">{peer.symbol}</span>
                      <span className="peer-table-name">{peer.name}</span>
                    </>
                  );
                } else if (value == null) {
                  display = EMPTY;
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
