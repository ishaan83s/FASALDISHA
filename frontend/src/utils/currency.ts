/**
 * Format an INR numeric magnitude cleanly using Indian locale separators.
 * Shows whole rupees when exact (.00) and exact 2 decimals when fractional paise exist.
 */
export const formatInrNumber = (value: number): string => {
  const rounded2 = Math.round(value * 100) / 100;
  if (Math.abs(rounded2 - Math.round(rounded2)) < 0.005) {
    return Math.abs(Math.round(rounded2)).toLocaleString('en-IN');
  }
  return Math.abs(rounded2).toLocaleString('en-IN', {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });
};

/**
 * Format a nullable INR currency value with proper minus-sign placement (`−₹...`).
 */
export const formatInr = (value?: number | null): string => {
  if (value === null || value === undefined || Number.isNaN(value)) {
    return '—';
  }
  const rounded2 = Math.round(value * 100) / 100;
  return `${rounded2 < 0 ? '−₹' : '₹'}${formatInrNumber(rounded2)}`;
};
