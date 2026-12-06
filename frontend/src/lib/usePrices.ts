"use client";

import { createContext, useContext, useSyncExternalStore } from "react";

import type { PriceStore } from "./priceStore";

export const PriceStoreContext = createContext<PriceStore | null>(null);

export function usePriceStore(): PriceStore {
  const store = useContext(PriceStoreContext);
  if (!store) throw new Error("usePriceStore needs a PriceStoreContext provider");
  return store;
}

/** Re-renders on every price event and connection status change. */
export function usePrices() {
  const store = usePriceStore();
  return useSyncExternalStore(store.subscribe, store.getSnapshot, store.getSnapshot);
}
