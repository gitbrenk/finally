const usd = new Intl.NumberFormat("en-US", { style: "currency", currency: "USD" });
const plain = new Intl.NumberFormat("en-US", {
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
});
const qty = new Intl.NumberFormat("en-US", { maximumFractionDigits: 4 });

export const formatUsd = (value: number): string => usd.format(value);

/** 190.5 -> "190.50" (no currency sign, for dense price columns). */
export const formatPrice = (value: number | null | undefined): string =>
  value == null ? "—" : plain.format(value);

/** Signed money: +$12.30 / −$4.00. */
export const formatSignedUsd = (value: number): string =>
  `${value > 0 ? "+" : value < 0 ? "−" : ""}${usd.format(Math.abs(value))}`;

/** Inputs are percentages, not fractions (1.5 means 1.5 %). */
export const formatPercent = (value: number | null | undefined): string =>
  value == null ? "—" : `${value > 0 ? "+" : value < 0 ? "−" : ""}${Math.abs(value).toFixed(2)}%`;

export const formatQuantity = (value: number): string => qty.format(value);

export const trendClass = (value: number | null | undefined): string =>
  value == null || value === 0 ? "text-dim" : value > 0 ? "text-up" : "text-down";
