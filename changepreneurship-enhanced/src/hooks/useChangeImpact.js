/**
 * useChangeImpact — analyzes downstream impact when an assessment response changes.
 *
 * CEO doc Section 3.2: "The platform must propagate changes — if a foundational
 * answer changes, all downstream phases that relied on it are re-evaluated."
 *
 * Usage:
 *   const { analyzeChange, impactResult, isOpen, dismiss } = useChangeImpact();
 *   // after saving a response:
 *   analyzeChange('target_customer', 'teens', 'professionals', currentOutputs);
 */
import { useState, useCallback } from 'react';
import apiService from '../services/api.js';

export default function useChangeImpact() {
  const [impactResult, setImpactResult] = useState(null);
  const [isOpen, setIsOpen]             = useState(false);
  const [loading, setLoading]           = useState(false);

  const analyzeChange = useCallback(async (field, oldValue, newValue, currentOutputs = {}) => {
    if (!field || oldValue === newValue) return;
    setLoading(true);
    try {
      const res = await apiService.request('/v1/routing/change-impact', {
        method: 'POST',
        body: JSON.stringify({ field, old_value: oldValue, new_value: newValue, current_outputs: currentOutputs }),
      });
      if (res.success && res.data) {
        // Only open modal if impact is non-trivial
        const { severity_level = 0, affected_outputs = [] } = res.data;
        if (severity_level >= 2 || affected_outputs.length > 0) {
          setImpactResult(res.data);
          setIsOpen(true);
        }
      }
    } catch (_) {
      // Silently ignore — impact analysis is advisory only
    } finally {
      setLoading(false);
    }
  }, []);

  const dismiss = useCallback(() => {
    setIsOpen(false);
    setImpactResult(null);
  }, []);

  return { analyzeChange, impactResult, isOpen, dismiss, loading };
}
