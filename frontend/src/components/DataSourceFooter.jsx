import { useEffect, useState } from 'react';
import { fetchMeta } from '../api.js';
import './DataSourceFooter.css';

// A small, always-present footer line naming which market-data provider is
// actually serving the numbers on screen.
//
// This exists because of a real ambiguity the app used to have: prices and
// ratings could come from live data OR from a mock-data fallback, and
// nothing on screen said which. That fallback path has since been removed
// entirely (see Home.jsx / Category.jsx / StockDetail.jsx), but the
// question "where is this data actually coming from?" still matters -
// especially once Zerodha becomes an option alongside yfinance. This
// answers it in one glance, everywhere in the app.
function DataSourceFooter() {
  const [meta, setMeta] = useState(null);

  useEffect(() => {
    const controller = new AbortController();
    // Silently ignored on failure: a missing footer is a minor cosmetic
    // loss, not worth showing an error banner for on every single page.
    fetchMeta({ signal: controller.signal })
      .then(setMeta)
      .catch(() => {});
    return () => controller.abort();
  }, []);

  if (!meta) return null;

  const provider = meta.market_data_provider;

  return (
    <footer className="data-source-footer">
      <span>Market data: {provider.display_name}</span>
      {!provider.ready && (
        <span className="data-source-footer-warning" title={provider.message || undefined}>
          {' '}
          · not connected, showing last saved data
        </span>
      )}
    </footer>
  );
}

export default DataSourceFooter;
