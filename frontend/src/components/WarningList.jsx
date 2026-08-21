import './WarningList.css';

// A small reusable list component with an icon per line.
// variant="positive" -> green checkmarks (used for "Why this rating?")
// variant="warning"  -> amber warning icons (used for "Things to watch")
function WarningList({ title, items, variant }) {
  const icon = variant === 'positive' ? '✓' : '⚠';

  return (
    <div className="warning-list">
      <div className="warning-list-title">{title}</div>
      <ul className={`warning-list-items ${variant}`}>
        {items.map((item, index) => (
          <li key={index}>
            <span className="warning-list-icon">{icon}</span>
            <span>{item}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}

export default WarningList;
