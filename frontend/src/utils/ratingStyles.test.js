import fs from 'node:fs';
import { describe, expect, it } from 'vitest';
import { isRealRating, ratingColorVar } from './ratingStyles.js';

const FALLBACK = 'var(--text-secondary)';

describe('ratingColorVar', () => {
  it.each([
    ['Strong Setup', 'var(--accent-green)'],
    ['Positive', 'var(--accent-green)'],
    ['Mixed', 'var(--accent-blue)'],
    ['Caution', 'var(--accent-amber)'],
    ['Weak Setup', 'var(--accent-red)'],
    ['Insufficient Data', 'var(--text-tertiary)'],
  ])('%s -> %s', (rating, color) => {
    expect(ratingColorVar(rating)).toBe(color);
  });

  it('falls back to a neutral colour for unknown labels', () => {
    expect(ratingColorVar('Something New')).toBe(FALLBACK);
    expect(ratingColorVar(undefined)).toBe(FALLBACK);
  });
});

describe('contract with the backend (scoring.py)', () => {
  // REGRESSION GUARD. The frontend once mapped colours for labels the
  // backend never produced ("Steady", "Watchlist"...), so almost every
  // rating silently rendered in the default grey. This reads the labels the
  // Python code can actually emit and checks each one has a real colour.
  const source = fs.readFileSync(new URL('../../../scoring.py', import.meta.url), 'utf-8');
  const labels = [...source.matchAll(/(?:label\s*=|"Label":)\s*"([^"]+)"/g)].map((m) => m[1]);

  it('found the labels in scoring.py', () => {
    expect(labels).toEqual(
      expect.arrayContaining(['Strong Setup', 'Positive', 'Mixed', 'Caution', 'Weak Setup'])
    );
    expect(labels).toContain('Insufficient Data');
  });

  it.each([...new Set(labels)])('backend label "%s" has an explicit colour', (label) => {
    expect(ratingColorVar(label)).not.toBe(FALLBACK);
  });
});

describe('isRealRating', () => {
  it('is true for genuine verdicts', () => {
    expect(isRealRating('Strong Setup')).toBe(true);
    expect(isRealRating('Weak Setup')).toBe(true);
  });

  it('is false for the placeholder and for nothing', () => {
    expect(isRealRating('Insufficient Data')).toBe(false);
    expect(isRealRating('')).toBe(false);
    expect(isRealRating(undefined)).toBe(false);
  });
});
