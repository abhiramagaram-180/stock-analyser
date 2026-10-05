// ============================================================================
// format.js - consistent number formatting across the whole app.
//
// Every one of these returns the em-dash "—" for null/undefined rather
// than crashing or printing "null". Real stock data has gaps (a company
// with no ROE, a stock with too little history for a 50 DMA), and the UI
// has to show that honestly instead of breaking.
//
// This also fixes a rough edge where raw API values reached the screen
// unformatted - a P/E rendered as "16.723576" instead of "16.72".
// ============================================================================

export const EMPTY = '—';

function isMissing(value) {
  return value === null || value === undefined || Number.isNaN(value);
}

/** Rupee amount: 2302 -> "₹2,302.00" */
export function formatCurrency(value, decimals = 2) {
  if (isMissing(value)) return EMPTY;
  return `₹${Number(value).toLocaleString('en-IN', {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  })}`;
}

/** Plain number to a fixed precision: 16.723576 -> "16.72" */
export function formatNumber(value, decimals = 2) {
  if (isMissing(value)) return EMPTY;
  return Number(value).toFixed(decimals);
}

/**
 * Percentage. The backend already converts fractions to whole percents for
 * peer/fundamental fields, so this only appends the sign: 13.9 -> "13.9%"
 */
export function formatPercent(value, decimals = 1) {
  if (isMissing(value)) return EMPTY;
  return `${Number(value).toFixed(decimals)}%`;
}

/**
 * Market cap in Indian units, because raw rupees are unreadable:
 * 8328837070848 -> "₹8.33 L Cr"
 *
 * 1 crore = 10,000,000 and 1 lakh crore = 1,000,000,000,000 - the units
 * Indian financial media actually uses.
 */
export function formatMarketCap(value) {
  if (isMissing(value)) return EMPTY;

  const number = Number(value);
  const LAKH_CRORE = 1e12;
  const CRORE = 1e7;

  if (number >= LAKH_CRORE) return `₹${(number / LAKH_CRORE).toFixed(2)} L Cr`;
  if (number >= CRORE) return `₹${Math.round(number / CRORE).toLocaleString('en-IN')} Cr`;
  return formatCurrency(number, 0);
}

/** A date string from the API: "2026-08-21" -> "21 Aug 2026" */
export function formatDate(value) {
  if (!value) return EMPTY;
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return EMPTY;
  // The API sends a plain calendar date ("2026-08-21"), which JavaScript
  // parses as midnight UTC. Formatting in the viewer's LOCAL timezone would
  // show the previous day for anyone west of UTC (e.g. the US), so format in
  // UTC to keep the calendar day exactly as sent.
  return date.toLocaleDateString('en-IN', {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
    timeZone: 'UTC',
  });
}
