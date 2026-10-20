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

  const analyzeChanges = useCallback(async (changes = []) => {
    const meaningfulChanges = changes.filter(change => (
      change?.field
      && JSON.stringify(change.old_value) !== JSON.stringify(change.new_value)
    ))
    if (meaningfulChanges.length === 0) return { success: true, impact: null }
    setLoading(true);
    try {
      const responses = await Promise.all(meaningfulChanges.map(change => apiService.request(
        '/v1/routing/change-impact',
        {
          method: 'POST',
          body: JSON.stringify(change),
        },
      )))
      if (responses.some(response => !response.success || !response.data)) {
        return { success: false, error: 'Could not analyze the impact of your changed answers.' }
      }

      const results = responses.map(response => response.data)
      const impact = {
        severity_level: Math.max(...results.map(result => result.severity_level || 0)),
        changed_fields: results.map(result => result.changed_field).filter(Boolean),
        requires_user_approval: results.some(result => result.requires_user_approval),
        affected_outputs: results.flatMap(result => result.affected_outputs || []),
        upstream_impact: [...new Set(results.flatMap(result => result.upstream_impact || []))],
        downstream_impact: [...new Set(results.flatMap(result => result.downstream_impact || []))],
        sidestream_impact: [...new Set(results.flatMap(result => result.sidestream_impact || []))],
        recommendation: results
          .sort((a, b) => (b.severity_level || 0) - (a.severity_level || 0))[0]?.recommendation || '',
      }
      if (impact.severity_level >= 2 || impact.affected_outputs.length > 0) {
        setImpactResult(impact)
        setIsOpen(true)
      }
      return { success: true, impact }
    } catch (error) {
      return {
        success: false,
        error: error?.message || 'Could not analyze the impact of your changed answers.',
      }
    } finally {
      setLoading(false);
    }
  }, []);

  const dismiss = useCallback(() => {
    setIsOpen(false);
    setImpactResult(null);
  }, []);

  return { analyzeChanges, impactResult, isOpen, dismiss, loading };
}
