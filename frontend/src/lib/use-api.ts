"use client";

import { useCallback, useEffect, useState } from "react";
import { api } from "./api";

/** Fetch JSON from the factory API, optionally re-polling every `pollMs`. */
export function useApi<T>(path: string | null, pollMs?: number) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    if (!path) return;
    try {
      setData(await api<T>(path));
      setError(null);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  }, [path]);

  useEffect(() => {
    const first = setTimeout(load, 0);
    const t = pollMs ? setInterval(load, pollMs) : undefined;
    return () => {
      clearTimeout(first);
      clearInterval(t);
    };
  }, [load, pollMs]);

  return { data, error, reload: load };
}
