import { useSyncExternalStore } from "react";

const subscribe = () => () => undefined;

/**
 * False on the server and for the first render, then true. Use it for what
 * only the browser knows, such as the reader's time zone.
 */
export function useHydrated(): boolean {
  return useSyncExternalStore(subscribe, () => true, () => false);
}
