import process from 'node:process';
import { afterEach, describe, expect, it } from 'vitest';
import {
  EMPTY,
  formatCurrency,
  formatDate,
  formatMarketCap,
  formatNumber,
  formatPercent,
} from './format.js';

const MISSING = [null, undefined, NaN];

describe('missing values never render as "null" or "NaN"', () => {
  it.each(MISSING)('every formatter turns %s into an em-dash', (value) => {
    expect(formatCurrency(value)).toBe(EMPTY);
    expect(formatNumber(value)).toBe(EMPTY);
    expect(formatPercent(value)).toBe(EMPTY);
    expect(formatMarketCap(value)).toBe(EMPTY);
  });

  it('but a real zero is a real value, not "missing"', () => {
    expect(formatNumber(0)).toBe('0.00');
    expect(formatPercent(0)).toBe('0.0%');
    expect(formatCurrency(0)).toBe('₹0.00');
  });
});

describe('formatCurrency', () => {
  it('uses Indian digit grouping', () => {
    expect(formatCurrency(2302)).toBe('₹2,302.00');
    expect(formatCurrency(1234567.5)).toBe('₹12,34,567.50');
  });

  it('respects the decimals argument', () => {
    expect(formatCurrency(99.5, 0)).toBe('₹100');
    expect(formatCurrency(99.5, 1)).toBe('₹99.5');
  });
});

describe('formatNumber / formatPercent', () => {
  it('rounds a raw API float instead of printing all of it', () => {
    expect(formatNumber(16.723576)).toBe('16.72');
    expect(formatNumber(16.723576, 1)).toBe('16.7');
  });

  it('appends a percent sign and honours precision', () => {
    expect(formatPercent(13.9)).toBe('13.9%');
    expect(formatPercent(2.826, 2)).toBe('2.83%');
  });
});

describe('formatMarketCap', () => {
  it('uses lakh-crore for the very large', () => {
    expect(formatMarketCap(8328837070848)).toBe('₹8.33 L Cr');
    expect(formatMarketCap(1e12)).toBe('₹1.00 L Cr');
  });

  it('uses crore with digit grouping for mid-sized values', () => {
    expect(formatMarketCap(65551769600)).toBe('₹6,555 Cr');
  });

  it('falls back to plain rupees below one crore', () => {
    expect(formatMarketCap(5_000_000)).toBe('₹50,00,000');
  });

  it('switches unit exactly at the boundary', () => {
    expect(formatMarketCap(999_999_999_999)).toContain('Cr');
    expect(formatMarketCap(999_999_999_999)).not.toContain('L Cr');
  });
});

describe('formatDate', () => {
  const originalTz = process.env.TZ;

  afterEach(() => {
    if (originalTz === undefined) delete process.env.TZ;
    else process.env.TZ = originalTz;
  });

  it('formats an API date', () => {
    expect(formatDate('2026-08-21')).toBe('21 Aug 2026');
  });

  it('returns an em-dash for empty or garbage input', () => {
    expect(formatDate(null)).toBe(EMPTY);
    expect(formatDate('')).toBe(EMPTY);
    expect(formatDate('not a date')).toBe(EMPTY);
  });

  it.each(['America/Los_Angeles', 'Asia/Kolkata', 'Pacific/Auckland', 'UTC'])(
    'shows the same calendar day in every timezone (%s)',
    (timezone) => {
      // The API sends a plain calendar date. It must not shift by a day
      // just because the viewer's browser is west of UTC.
      process.env.TZ = timezone;
      expect(formatDate('2026-08-21')).toBe('21 Aug 2026');
    }
  );
});
