import { ColorType, type DeepPartial, type ChartOptions } from "lightweight-charts";

// Canvas text can't resolve CSS variables, so read the next/font family at runtime.
function monoFamily(): string {
  const v = getComputedStyle(document.documentElement).getPropertyValue("--font-plex-mono").trim();
  return v ? `${v}, monospace` : "monospace";
}

export const chartOptions = (): DeepPartial<ChartOptions> => ({
  autoSize: true,
  layout: {
    background: { type: ColorType.Solid, color: "transparent" },
    textColor: "#7f8a99",
    fontFamily: monoFamily(),
    fontSize: 11,
    attributionLogo: false,
  },
  grid: {
    vertLines: { color: "rgba(36, 48, 66, 0.5)" },
    horzLines: { color: "rgba(36, 48, 66, 0.5)" },
  },
  rightPriceScale: { borderColor: "#243042" },
  timeScale: { borderColor: "#243042", timeVisible: true, secondsVisible: true },
  crosshair: {
    vertLine: { color: "#7f8a99", labelBackgroundColor: "#18212d" },
    horzLine: { color: "#7f8a99", labelBackgroundColor: "#18212d" },
  },
});
