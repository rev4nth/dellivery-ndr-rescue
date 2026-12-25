"use client";

import { useSyncExternalStore } from "react";

import { getOperator, sessionEnded, subscribe } from "@/lib/session";

/** The operator's name, "" when signed out, or null while the page is still loading. */
export const useOperator = () =>
  useSyncExternalStore<string | null>(subscribe, getOperator, () => null);
export const useSessionEnded = () => useSyncExternalStore(subscribe, sessionEnded, () => false);
