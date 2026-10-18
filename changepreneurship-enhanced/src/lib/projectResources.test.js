import test from 'node:test';
import assert from 'node:assert/strict';
import { filterResources, isResourceCatalogue, isResourceLink } from './projectResources.js';

const item = { id: 'plan', title: 'Bedrijfsplan', description: 'Strategie en keuzes', category: 'Strategie', kind: 'Google Docs', status: 'current', url: 'https://docs.google.com/document/d/test-only/edit' };
const resources = [item, { ...item, id: 'old', status: 'archive' }, { ...item, id: 'finance', category: 'Financiën', title: 'Financieel model' }];
test('resource filtering combines query, category and archive without mutation', () => {
  assert.equal(filterResources(resources).length, 2);
  assert.deepEqual(filterResources(resources, { query: '  BEDRIJFS  ', category: 'Strategie' }), [item]);
  assert.equal(filterResources(resources, { status: 'archive' })[0].id, 'old');
  assert.equal(filterResources(resources, { query: 'unknown' }).length, 0);
  assert.equal(resources.length, 3);
});
test('resource catalogue rejects malformed payloads and duplicate identifiers', () => {
  assert.equal(isResourceCatalogue({ resources }), true);
  assert.equal(isResourceCatalogue({ resources: [] }), true);
  for (const data of [null, {}, { resources: [null] }, { resources: [item, item] }, { resources: [{ ...item, status: 'public' }] }]) {
    assert.equal(isResourceCatalogue(data), false);
  }
});
test('resource links cannot execute scripts or escape their source hosts', () => {
  for (const url of ['javascript:alert(1)', 'http://docs.google.com/test', 'https://docs.google.com.evil.test', 'https://user:pass@docs.google.com/test', 'https://trello.com/invite/test', 'https://docs.google.com/\nfoo']) {
    assert.equal(isResourceLink(url), false);
  }
  assert.equal(isResourceLink(item.url), true);
});
