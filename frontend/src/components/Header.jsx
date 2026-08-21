import './Header.css';

// Simple top-of-page title. Kept as its own component so the home page
// layout (Header + SearchBar) stays easy to read in Home.jsx.
function Header() {
  return (
    <header className="app-header">
      <h1 className="app-title">Stock Analyser</h1>
    </header>
  );
}

export default Header;
