import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';

import {
  extractActiveCrossAxisRisks,
  filterBookChapters,
  filterKnowledgeGraphFacts,
  filterOnlineSteps,
  filterTreeNodes,
  findCurrentOnlineStep,
  findSubnodesForComponent,
  getStatusMeta,
  sortFailureWarnings,
  toggleStepCheckMap,
} from './ventureTreeState.js';

const appSource = readFileSync(new URL('../../App.jsx', import.meta.url), 'utf8');
const navSource = readFileSync(new URL('../../lib/experienceNavigation.js', import.meta.url), 'utf8');
const apiSource = readFileSync(new URL('../../services/api.js', import.meta.url), 'utf8');

const SAMPLE_TREE = {
  tracks: {
    founder: {
      nodes: [
        {
          id: 'F2',
          title_nl: 'Financiele buffer',
          title_en: 'Financial buffer',
          status: 'gap',
          subnodes: [
            {
              id: 'F2.2',
              title_nl: 'Persoonlijke runway',
              title_en: 'Personal runway',
              status: 'gap',
              applicable: true,
              linked_components: ['founder_readiness'],
              determinants_nl: ['Minimaal 3-6 maanden liquide buffer'],
              determinants_en: ['Minimum 3-6 months liquid buffer'],
            },
          ],
        },
      ],
    },
    business: {
      nodes: [
        {
          id: 'B9',
          title_nl: 'Operatie & Locatie',
          title_en: 'Operations & Location',
          status: 'unassessed',
          subnodes: [
            {
              id: 'B9.5',
              title_nl: 'Fysieke locatie & huur',
              title_en: 'Physical location & lease',
              status: 'not_applicable',
              applicable: false,
              linked_components: ['physical_footprint'],
              determinants_nl: ['Huurvalkuilen checken'],
              determinants_en: ['Lease traps check'],
            },
            {
              id: 'B9.3',
              title_nl: 'Leveranciersselectie',
              title_en: 'Supplier selection',
              status: 'validated',
              applicable: true,
              linked_components: ['supply_chain'],
              determinants_nl: ['10-stappen leverancierscheck'],
              determinants_en: ['10-step supplier qualification'],
            },
          ],
        },
      ],
    },
  },
};

test('status metadata resolves known and fallback statuses', () => {
  assert.equal(getStatusMeta('blocked').tone, 'critical');
  assert.equal(getStatusMeta('validated').tone, 'success');
  assert.equal(getStatusMeta('unknown_state').nl, 'Niet getoetst');
});

test('filterTreeNodes filters by query, status, and applicability', () => {
  const byQuery = filterTreeNodes(SAMPLE_TREE.tracks.business.nodes, {
    query: 'leverancier',
    statusFilter: 'all',
    showInapplicable: true,
  });
  assert.equal(byQuery.length, 1);
  assert.deepEqual(byQuery[0].subnodes.map(s => s.id), ['B9.3']);

  const hideNa = filterTreeNodes(SAMPLE_TREE.tracks.business.nodes, {
    query: '',
    statusFilter: 'all',
    showInapplicable: false,
  });
  assert.deepEqual(hideNa[0].subnodes.map(s => s.id), ['B9.3']);
});

test('findSubnodesForComponent finds matching subnodes across both axes', () => {
  const hits = findSubnodesForComponent(SAMPLE_TREE, 'supply_chain');
  assert.equal(hits.length, 1);
  assert.equal(hits[0].id, 'B9.3');

  const founderHits = findSubnodesForComponent(SAMPLE_TREE, 'founder_readiness');
  assert.equal(founderHits[0].id, 'F2.2');
});

test('sortFailureWarnings orders by severity and extractActiveCrossAxisRisks isolates active edges', () => {
  const sorted = sortFailureWarnings([
    { id: 'w1', severity: 'medium' },
    { id: 'w2', severity: 'critical' },
    { id: 'w3', severity: 'high' },
  ]);
  assert.deepEqual(sorted.map(w => w.id), ['w2', 'w3', 'w1']);

  const risks = extractActiveCrossAxisRisks([
    { source: 'F1', target: 'B0', is_active_risk: false },
    { source: 'F2', target: 'B5', is_active_risk: true },
  ]);
  assert.equal(risks.length, 1);
  assert.equal(risks[0].source, 'F2');
});

test('frontend wiring includes blueprint route, navigation item, and api methods', () => {
  assert.match(appSource, /path="\/venture-blueprint"/);
  assert.match(appSource, /VentureBlueprintPage/);
  assert.match(navSource, /path:\s*'\/venture-blueprint'[\s\S]*icon:\s*'network'/);
  assert.match(apiSource, /async getVentureTree\(/);
  assert.match(apiSource, /async getOnlineBlueprintSteps\(/);
  assert.match(apiSource, /async getOnlineBlueprintChapters\(/);
  assert.match(apiSource, /async getOnlineBlueprintChapter\(/);
  assert.match(apiSource, /async updateVentureTreeContext\(/);
  assert.match(apiSource, /async getVenturePlaybook\(/);
});

test('online step helpers resolve current step, filter by chapter/query, and toggle checks', () => {
  const sampleSteps = [
    {
      id: 'OB-01',
      part_ref: 'Part I',
      book_chapters: [1, 2],
      status: 'validated',
      title_nl: 'Stap 1',
      title_en: 'Step 1',
      goal_nl: 'Niche',
      goal_en: 'Niche',
      linked_tree_nodes: ['B1.1'],
      checklist: [{ id: 'c1', title_nl: '3Cs', title_en: '3Cs', guidance_nl: '', guidance_en: '' }],
    },
    {
      id: 'OB-07',
      part_ref: 'Part V',
      book_chapters: [12, 17],
      status: 'in_progress',
      title_nl: 'Stap 7 — Accrual Boekhouding',
      title_en: 'Step 7 — Payments & Accrual Accounting',
      goal_nl: 'Voorraad accrual',
      goal_en: 'Inventory accrual books',
      linked_tree_nodes: ['B7.2'],
      checklist: [{ id: 'c7', title_nl: 'Accrual check', title_en: 'Accrual check', guidance_nl: '', guidance_en: '' }],
    },
  ];

  assert.equal(findCurrentOnlineStep(sampleSteps).id, 'OB-07');
  assert.equal(findCurrentOnlineStep([{ id: 'OB-01', status: 'validated' }]).id, 'OB-01');

  const filtered = filterOnlineSteps(sampleSteps, { query: 'accrual', statusFilter: 'all' });
  assert.deepEqual(filtered.map(s => s.id), ['OB-07']);

  assert.deepEqual(toggleStepCheckMap({ c1: true }, 'c1'), { c1: false });
  assert.deepEqual(toggleStepCheckMap({ c1: true }, 'c7'), { c7: true });
});

test('filterBookChapters filters accurately by Part ID and search query', () => {
  const sampleChapters = [
    {
      id: 'CH-16',
      chapter_number: 16,
      part_id: 'PART-V',
      title_nl: 'H16 — Juridische Bescherming',
      title_en: 'Ch. 16 — Making It All Legal',
      summary_nl: '6-entiteiten matrix en DMCA',
      summary_en: '6-entity matrix and DMCA takedowns',
      linked_steps: ['OB-03', 'OB-06'],
      linked_tree_nodes: ['B6.4'],
    },
    {
      id: 'CH-17',
      chapter_number: 17,
      part_id: 'PART-V',
      title_nl: 'H17 — Online Boekhouding',
      title_en: 'Ch. 17 — Online Business Accounting Tools',
      summary_nl: 'Lineaire afschrijving en nexus',
      summary_en: 'Straight-line depreciation and sales tax nexus',
      linked_steps: ['OB-07'],
      linked_tree_nodes: ['B7.2'],
    },
    {
      id: 'CH-10',
      chapter_number: 10,
      part_id: 'PART-III',
      title_nl: 'H10 — Marktplaatsoperatie',
      title_en: 'Ch. 10 — Running a Business on eBay',
      summary_nl: '7-daags schema',
      summary_en: '7-day timetable',
      linked_steps: ['OB-08'],
      linked_tree_nodes: ['B9.1'],
    },
  ];

  assert.equal(filterBookChapters(sampleChapters, { partFilter: 'PART-V' }).length, 2);
  assert.deepEqual(
    filterBookChapters(sampleChapters, { partFilter: 'PART-V', query: 'depreciation' }).map(c => c.id),
    ['CH-17']
  );
  assert.deepEqual(
    filterBookChapters(sampleChapters, { query: 'dmca' }).map(c => c.id),
    ['CH-16']
  );
});

test('filterKnowledgeGraphFacts and api.js wire CKPG v3.0 methods', () => {
  const sampleFacts = [
    {
      id: 'FACT_TARGET_WHO',
      domain: 'market',
      title_nl: 'Doelgroep & Persona',
      title_en: 'Target Customer & Persona',
      summary: 'Independent clinics',
      producers: ['ONB:q_who', 'P1:target_user_description'],
      consumers: ['P3:primary-persona', 'P4:target-segments'],
      chapters: ['CH-01'],
      playbook_nodes: ['B2.1'],
      is_stale_impacted: true,
    },
    {
      id: 'FACT_RUNWAY',
      domain: 'finance',
      title_nl: 'Cash Runway',
      title_en: 'Cash Runway',
      summary: '6 months',
      producers: ['P1:financial_runway_months'],
      consumers: ['P4:funding-strategy'],
      chapters: ['CH-17'],
      playbook_nodes: ['F2.4'],
      is_stale_impacted: false,
    },
  ];

  assert.deepEqual(
    filterKnowledgeGraphFacts(sampleFacts, { domainFilter: 'finance' }).map(f => f.id),
    ['FACT_RUNWAY']
  );
  assert.deepEqual(
    filterKnowledgeGraphFacts(sampleFacts, { staleOnly: true }).map(f => f.id),
    ['FACT_TARGET_WHO']
  );
  assert.deepEqual(
    filterKnowledgeGraphFacts(sampleFacts, { query: 'doelgroep' }).map(f => f.id),
    ['FACT_TARGET_WHO']
  );

  assert.match(apiSource, /async getKnowledgeGraphContext\(/);
  assert.match(apiSource, /async getKnowledgeGraphNode\(/);
  assert.match(apiSource, /async previewKnowledgeGraphImpact\(/);
  assert.match(apiSource, /async acknowledgeStaleNode\(/);
});
