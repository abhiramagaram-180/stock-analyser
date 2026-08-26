import { useState } from 'react';
import Home from './pages/Home.jsx';
import Category from './pages/Category.jsx';
import StockDetail from './pages/StockDetail.jsx';
import DataSourceFooter from './components/DataSourceFooter.jsx';
import './App.css';

// The whole app has three "screens": Home, a Category list, and a Stock
// Detail page. Instead of adding a routing library for just three screens,
// we track which one is active with a single piece of state - `view`.
//
// `view.screen` is one of 'home' | 'category' | 'detail'.
// The other fields on `view` carry whatever that screen needs
// (e.g. which stock symbol, or which category).
function App() {
  const [view, setView] = useState({ screen: 'home' });

  function goHome() {
    setView({ screen: 'home' });
  }

  function goToStock(symbol) {
    setView({ screen: 'detail', symbol });
  }

  function goToCategory(type, value) {
    // type is 'marketCap' or 'sector'; value is e.g. 'Large Cap' or 'Technology'
    setView({ screen: 'category', type, value });
  }

  let screen;
  if (view.screen === 'detail') {
    screen = <StockDetail symbol={view.symbol} onBack={goHome} />;
  } else if (view.screen === 'category') {
    screen = (
      <Category
        type={view.type}
        value={view.value}
        onSelectStock={goToStock}
        onBack={goHome}
      />
    );
  } else {
    screen = <Home onSelectStock={goToStock} onSelectCategory={goToCategory} />;
  }

  return (
    <>
      {screen}
      <DataSourceFooter />
    </>
  );
}

export default App;
