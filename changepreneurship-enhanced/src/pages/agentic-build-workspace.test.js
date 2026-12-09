import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';

const workspaceSource = readFileSync(
  new URL('../components/venture/AgenticBuildWorkspace.jsx', import.meta.url),
  'utf8',
);
const builderSource = readFileSync(new URL('./VentureBuilderPage.jsx', import.meta.url), 'utf8');

test('AgenticBuildWorkspace uses static apiService literal paths for all 3 agentic-build routes', () => {
  assert.match(workspaceSource, /apiService\.post\('\/ai\/agentic-build'/);
  assert.match(workspaceSource, /apiService\.get\(`\/ai\/agentic-build\/\$\{jobId\}`/);
  assert.match(workspaceSource, /apiService\.post\(`\/ai\/agentic-build\/\$\{job\.job_id\}\/rollback`/);
});

test('AgenticBuildWorkspace has self-contained EN/NL copy, 2.5x quote approval, 0-credit fallback, and provenance badges', () => {
  assert.match(workspaceSource, /const COPY = \{/);
  assert.match(workspaceSource, /\ben:\s*\{/);
  assert.match(workspaceSource, /\bnl:\s*\{/);
  assert.match(workspaceSource, /reviewAiUsageQuote\(quote,\s*locale\)/);
  assert.match(workspaceSource, /deterministic_template/);
  assert.match(workspaceSource, /MODEL_INFERENCE/);
  assert.match(workspaceSource, /ai_guardrails/);
  assert.match(workspaceSource, /STATUS: DRAFT/);
  assert.match(workspaceSource, /accepted_by_user/);
  assert.match(workspaceSource, /action:\s*'update_pillar'/);
  assert.match(workspaceSource, /onOpenRealityCheck/);
  assert.match(workspaceSource, /019-FAB/);
});

test('VentureBuilderPage mounts AgenticBuildWorkspace trigger and RealityCheckDrawer badge safely', () => {
  assert.match(builderSource, /import AgenticBuildWorkspace from '\.\.\/components\/venture\/AgenticBuildWorkspace'/);
  assert.match(builderSource, /import RealityCheckDrawer from '\.\.\/components\/venture\/RealityCheckDrawer'/);
  assert.match(builderSource, /data-testid="builder-agentic-build-trigger"/);
  assert.match(builderSource, /data-testid="builder-reality-check-badge"/);
  assert.match(builderSource, /<AgenticBuildWorkspace/);
  assert.match(builderSource, /<RealityCheckDrawer/);
  assert.match(builderSource, /foundationVisited && <LoadedModule resource=\{foundationsModule\}/);
});
