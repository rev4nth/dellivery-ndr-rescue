"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import { ApiError } from "@/services/api-client";

type Result<T> = { key: string; data?: T; error?: ApiError };

/** Load now, then refresh on an interval. Old data stays visible if a refresh fails. */
export function usePoll<T>(key: string, load: () => Promise<T>, everyMs: number) {
  const [result, setResult] = useState<Result<T>>({ key });
  const loader = useRef(load);
  const current = useRef(key);

  useEffect(() => {
    loader.current = load;
    current.current = key;
  });

  const refresh = useCallback(async () => {
    const asked = current.current;
    try {
      const data = await loader.current();
      if (current.current === asked) setResult({ key: asked, data });
    } catch (cause) {
      const error = cause instanceof ApiError ? cause : new ApiError("Unexpected error", 0);
      if (current.current === asked)
        setResult((old) => ({ key: asked, data: old.key === asked ? old.data : undefined, error }));
    }
  }, []);

  useEffect(() => {
    let timer: ReturnType<typeof setTimeout>;
    let stopped = false;
    const tick = async () => {
      if (!document.hidden) await refresh();
      if (!stopped) timer = setTimeout(tick, everyMs);
    };
    void tick();
    return () => {
      stopped = true;
      clearTimeout(timer);
    };
  }, [key, everyMs, refresh]);

  const fresh = result.key === key;
  return {
    data: fresh ? result.data : undefined,
    error: fresh ? result.error : undefined,
    refresh,
  };
}
