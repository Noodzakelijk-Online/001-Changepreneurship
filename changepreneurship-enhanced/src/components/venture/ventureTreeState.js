/**
 * Pure state, filtering, and cross-link helpers for the Dual-Axis Venture Tree Explorer.
 */

export const NODE_STATUS_META = {
  blocked: {
    nl: 'Geblokkeerd',
    en: 'Blocked',
    tone: 'critical',
    order: 0,
  },
  gap: {
    nl: 'Aandachtspunt',
    en: 'Gap',
    tone: 'warning',
    order: 1,
  },
  in_progress: {
    nl: 'In uitvoering',
    en: 'In Progress',
    tone: 'progress',
    order: 2,
  },
  unassessed: {
    nl: 'Niet getoetst',
    en: 'Unassessed',
    tone: 'neutral',
    order: 3,
  },
  validated: {
    nl: 'Gevalideerd',
    en: 'Validated',
    tone: 'success',
    order: 4,
  },
  not_applicable: {
    nl: 'N.v.t.',
    en: 'N/A',
    tone: 'muted',
    order: 5,
  },
};

export const SAFETY_TIER_STATUS_META = {
  locked: {
    nl: 'Geblokkeerd',
    en: 'Locked',
    tone: 'critical',
  },
  attention: {
    nl: 'Aandacht vereist',
    en: 'Attention needed',
    tone: 'warning',
  },
  ready: {
    nl: 'Vrijgegeven',
    en: 'Ready',
    tone: 'success',
  },
};

export function getStatusMeta(status) {
  return NODE_STATUS_META[status] || NODE_STATUS_META.unassessed;
}

export function filterTreeNodes(nodes = [], { query = '', statusFilter = 'all', showInapplicable = true } = {}) {
  const q = String(query || '').trim().toLowerCase();

  return nodes
    .map(node => {
      const filteredSubs = (node.subnodes || []).filter(sub => {
        if (!showInapplicable && !sub.applicable) return false;
        if (statusFilter !== 'all' && sub.status !== statusFilter) return false;
        if (!q) return true;

        const haystack = [
          sub.id,
          sub.title_nl,
          sub.title_en,
          ...(sub.determinants_nl || []),
          ...(sub.determinants_en || []),
          ...(sub.linked_components || []),
          ...(sub.linked_phases || []),
        ]
          .join(' ')
          .toLowerCase();

        return haystack.includes(q);
      });

      const nodeMatchesSelf =
        (!q ||
          [node.id, node.title_nl, node.title_en, node.summary_nl, node.summary_en]
            .join(' ')
            .toLowerCase()
            .includes(q)) &&
        (statusFilter === 'all' || node.status === statusFilter);

      if (filteredSubs.length === 0 && (!nodeMatchesSelf || statusFilter !== 'all')) {
        return null;
      }

      if (q && filteredSubs.length === 0 && !nodeMatchesSelf) {
        return null;
      }

      return {
        ...node,
        subnodes: filteredSubs.length > 0 ? filteredSubs : nodeMatchesSelf ? node.subnodes || [] : [],
      };
    })
    .filter(Boolean);
}

export function findSubnodesForComponent(treeData, componentId) {
  if (!treeData || !componentId) return [];
  const allNodes = [
    ...(treeData.tracks?.founder?.nodes || []),
    ...(treeData.tracks?.business?.nodes || []),
  ];
  const matches = [];
  for (const node of allNodes) {
    for (const sub of node.subnodes || []) {
      const comps = sub.linked_components || sub.venture_component_ids || [];
      if (comps.includes(componentId)) {
        matches.push(sub);
      }
    }
  }
  return matches;
}

export function sortFailureWarnings(warnings = []) {
  const rank = { critical: 0, high: 1, medium: 2, warning: 2, low: 3 };
  return [...warnings].sort((a, b) => (rank[a.severity] ?? 9) - (rank[b.severity] ?? 9));
}

export function extractActiveCrossAxisRisks(crossAxisImpacts = []) {
  return crossAxisImpacts.filter(edge => Boolean(edge.is_active_risk));
}

export function findCurrentOnlineStep(steps = []) {
  if (!Array.isArray(steps) || steps.length === 0) return null;
  return steps.find(step => step.status !== 'validated') || steps[steps.length - 1];
}

export function filterOnlineSteps(steps = [], { query = '', statusFilter = 'all' } = {}) {
  const q = String(query || '').trim().toLowerCase();
  return (steps || []).filter(step => {
    if (statusFilter !== 'all' && step.status !== statusFilter) return false;
    if (!q) return true;
    const checklistText = (step.checklist || [])
      .flatMap(item => [item.id, item.title_nl, item.title_en, item.guidance_nl, item.guidance_en])
      .join(' ');
    const chaptersText = (step.book_chapters || []).map(c => `ch ${c} ch.${c}`).join(' ');
    const haystack = [
      step.id,
      step.part_ref,
      step.title_nl,
      step.title_en,
      step.goal_nl,
      step.goal_en,
      ...(step.linked_tree_nodes || []),
      chaptersText,
      checklistText,
    ]
      .join(' ')
      .toLowerCase();
    return haystack.includes(q);
  });
}

export function toggleStepCheckMap(currentChecks = {}, checkId) {
  if (!checkId) return {};
  return { [checkId]: !currentChecks?.[checkId] };
}

export function filterBookChapters(chapters = [], { query = '', partFilter = 'all' } = {}) {
  const q = String(query || '').trim().toLowerCase();
  return (chapters || []).filter(ch => {
    if (partFilter !== 'all' && ch.part_id !== partFilter) return false;
    if (!q) return true;
    const haystack = [
      ch.id,
      `ch ${ch.chapter_number}`,
      `h${ch.chapter_number}`,
      ch.part_id,
      ch.title_nl,
      ch.title_en,
      ch.summary_nl,
      ch.summary_en,
      ...(ch.linked_steps || []),
      ...(ch.linked_tree_nodes || []),
    ]
      .join(' ')
      .toLowerCase();
    return haystack.includes(q);
  });
}

export function filterKnowledgeGraphFacts(
  facts = [],
  { query = '', domainFilter = 'all', staleOnly = false } = {}
) {
  const q = String(query || '').trim().toLowerCase();
  return (facts || []).filter(fact => {
    if (domainFilter !== 'all' && fact.domain !== domainFilter) return false;
    if (staleOnly && !fact.is_stale_impacted) return false;
    if (!q) return true;
    const haystack = [
      fact.id,
      fact.domain,
      fact.title_nl,
      fact.title_en,
      fact.summary,
      ...(fact.producers || []),
      ...(fact.consumers || []),
      ...(fact.chapters || []),
      ...(fact.playbook_nodes || []),
    ]
      .join(' ')
      .toLowerCase();
    return haystack.includes(q);
  });
}
