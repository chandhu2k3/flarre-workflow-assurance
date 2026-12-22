import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { api } from "../lib/api";
import type { MetaResponse, Reviewer } from "../types";

interface AppContextValue {
  meta: MetaResponse | null;
  metaError: string | null;
  metaLoading: boolean;
  reloadMeta: () => Promise<void>;
  reviewer: Reviewer | null;
  reviewerId: string;
  setReviewerId: (id: string) => void;
  queueCount: number;
  refreshQueueCount: () => Promise<void>;
}

const AppContext = createContext<AppContextValue | null>(null);
const REVIEWER_STORAGE_KEY = "flarre-assurance-reviewer";

export function AppProvider({ children }: { children: ReactNode }) {
  const [meta, setMeta] = useState<MetaResponse | null>(null);
  const [metaError, setMetaError] = useState<string | null>(null);
  const [metaLoading, setMetaLoading] = useState(true);
  const [reviewerId, setReviewerIdState] = useState<string>(() => {
    try {
      return window.localStorage.getItem(REVIEWER_STORAGE_KEY) ?? "";
    } catch {
      return "";
    }
  });
  const [queueCount, setQueueCount] = useState(0);

  const reloadMeta = useCallback(async () => {
    setMetaLoading(true);
    setMetaError(null);
    try {
      const next = await api.getMeta();
      setMeta(next);
      setReviewerIdState((current) => {
        const valid = next.reviewers.some((reviewer) => reviewer.id === current);
        return valid ? current : next.reviewers[0]?.id ?? "";
      });
    } catch (error) {
      setMetaError(error instanceof Error ? error.message : "Unable to load environment metadata.");
    } finally {
      setMetaLoading(false);
    }
  }, []);

  useEffect(() => {
    void reloadMeta();
  }, [reloadMeta]);

  useEffect(() => {
    if (!reviewerId) return;
    try {
      window.localStorage.setItem(REVIEWER_STORAGE_KEY, reviewerId);
    } catch {
      // Local storage can be disabled; the selected reviewer still works for this session.
    }
  }, [reviewerId]);

  const setReviewerId = useCallback((id: string) => setReviewerIdState(id), []);

  const refreshQueueCount = useCallback(async () => {
    try {
      const response = await api.listFindings({ status: "active", limit: 1 });
      setQueueCount(response.total);
    } catch {
      // The badge is non-critical; pages show their own error state if the API is unavailable.
    }
  }, []);

  const reviewer = useMemo(
    () => meta?.reviewers.find((item) => item.id === reviewerId) ?? null,
    [meta, reviewerId],
  );

  const value = useMemo<AppContextValue>(
    () => ({
      meta,
      metaError,
      metaLoading,
      reloadMeta,
      reviewer,
      reviewerId,
      setReviewerId,
      queueCount,
      refreshQueueCount,
    }),
    [meta, metaError, metaLoading, reloadMeta, reviewer, reviewerId, setReviewerId, queueCount, refreshQueueCount],
  );

  return <AppContext.Provider value={value}>{children}</AppContext.Provider>;
}

export function useApp(): AppContextValue {
  const context = useContext(AppContext);
  if (!context) throw new Error("useApp must be used inside AppProvider");
  return context;
}
