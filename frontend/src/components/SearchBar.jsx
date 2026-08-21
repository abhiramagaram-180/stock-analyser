import { useState, useRef, useEffect } from 'react';
import './SearchBar.css';

// SearchBar is a "controlled input": its value lives in React state
// (`query`), not in the DOM. As the user types, we filter the `stocks`
// list (passed in as a prop) and show matching suggestions.
//
// Later, when a real backend exists, only the filtering logic here needs
// to change (e.g. call an API instead of filtering an array) - the rest
// of the component and the way it's used stays the same.
function SearchBar({ stocks, onSelectStock }) {
  const [query, setQuery] = useState('');
  const [isFocused, setIsFocused] = useState(false);
  const containerRef = useRef(null);

  const trimmedQuery = query.trim().toLowerCase();

  const matches =
    trimmedQuery.length === 0
      ? []
      : stocks.filter(
          (stock) =>
            stock.symbol.toLowerCase().includes(trimmedQuery) ||
            stock.name.toLowerCase().includes(trimmedQuery)
        );

  const showSuggestions = isFocused && matches.length > 0;

  // Close the suggestion list when the user clicks anywhere outside it
  useEffect(() => {
    function handleClickOutside(event) {
      if (containerRef.current && !containerRef.current.contains(event.target)) {
        setIsFocused(false);
      }
    }
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  function handleSelect(symbol) {
    onSelectStock(symbol);
    setQuery('');
    setIsFocused(false);
  }

  return (
    <div className="search-bar" ref={containerRef}>
      <div className="search-input-wrapper">
        <svg
          className="search-icon"
          width="16"
          height="16"
          viewBox="0 0 24 24"
          fill="none"
          aria-hidden="true"
        >
          <circle cx="11" cy="11" r="7" stroke="currentColor" strokeWidth="2" />
          <line x1="16.65" y1="16.65" x2="21" y2="21" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />
        </svg>
        <input
          type="text"
          className="search-input"
          placeholder="Search TCS, INFY, RELIANCE..."
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          onFocus={() => setIsFocused(true)}
          aria-label="Search for a stock"
          aria-expanded={showSuggestions}
          aria-autocomplete="list"
          role="combobox"
        />
      </div>

      {/* The suggestion list is always in the DOM once there's a query,
          and CSS handles the fade/slide-in animation via the "open" class.
          This keeps the transition smooth instead of appearing abruptly. */}
      <ul className={`search-suggestions ${showSuggestions ? 'open' : ''}`} role="listbox">
        {matches.map((stock) => (
          <li key={stock.symbol} role="option" aria-selected="false">
            <button
              type="button"
              className="search-suggestion-item"
              onClick={() => handleSelect(stock.symbol)}
            >
              <span className="suggestion-symbol">{stock.symbol}</span>
              <span className="suggestion-name">{stock.name}</span>
            </button>
          </li>
        ))}
      </ul>
    </div>
  );
}

export default SearchBar;
