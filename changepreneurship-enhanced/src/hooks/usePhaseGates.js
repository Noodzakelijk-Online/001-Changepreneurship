/**
 * usePhaseGates — fetches live phase gate status from the backend.
 * Returns a map { phaseId: 'LOCKED' | 'NOT_STARTED' | 'IN_PROGRESS' | 'COMPLETED' }
 * and a helper isAccessible(phaseId) → boolean.
 *
 * Only fetches when the user is authenticated.
 * Re-fetches when `refreshKey` changes (e.g. after completing a phase).
 */
import { useState, useEffect, useCallback } from 'react';
import apiService from '../services/api.js';

export default function usePhaseGates(refreshKey = 0) {
  const [gates, setGates]       = useState({});   // { phaseId: status }
  const [progress, setProgress] = useState({});   // { phaseId: pct }
  const [loading, setLoading]   = useState(true);
  const [fetched, setFetched]   = useState(false);

  const load = useCallback(async () => {
    if (!apiService.isAuthenticated()) {
      setLoading(false);
      return;
    }
    try {
      const res = await apiService.request('/v1/progress/phases');
      if (res.success && res.data?.phases) {
        const g = {};
        const p = {};
        res.data.phases.forEach(ph => {
          g[ph.id] = ph.status;
          p[ph.id] = ph.progress_percentage ?? 0;
        });
        setGates(g);
        setProgress(p);
      }
    } catch (_) {
      // Network/auth error — leave gates empty (open access)
    } finally {
      setLoading(false);
      setFetched(true);
    }
  }, []);

  useEffect(() => {
    setLoading(true);
    load();
  }, [load, refreshKey]);

  /** A phase is accessible if it is NOT 'LOCKED' (or gates haven't loaded yet). */
  const isAccessible = useCallback(
    (phaseId) => {
      if (!fetched || loading) return true; // optimistic while loading
      const status = gates[phaseId];
      if (!status) return true; // unknown → allow
      return status !== 'LOCKED';
    },
    [gates, fetched, loading],
  );

  const getStatus  = (phaseId) => gates[phaseId] || 'NOT_STARTED';
  const getProgress = (phaseId) => progress[phaseId] ?? 0;

  return { gates, progress, loading, fetched, isAccessible, getStatus, getProgress };
}
