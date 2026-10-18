import test from 'node:test';
import assert from 'node:assert/strict';
import { filterResources, isResourceCatalogue, isResourceLink } from './projectResources.js';

const resource = {
  id: 'business-plan', title: 'Bedrijfsplan', title_en: 'Business plan',
  description: 'Huidig plan', description_en: 'Current plan', category: 'Strategie',
  category_nl: 'Strategie', kind: 'Google Docs', status: 'current',
  url: 'https://docs.google.com/document/d/example/edit',
};

test('resource links only allow HTTPS links on the approved document and repository domains', () => {
  assert.equal(isResourceLink(resource.url), true);
  assert.equal(isResourceLink('http://docs.google.com/document/d/example'), false);
  assert.equal(isResourceLink('https://docs.google.com.evil.example/document/d/example'), false);
  assert.equal(isResourceLink('https://user:pass@github.com/org/repo'), false);
  assert.equal(isResourceLink('https://example.com/private'), false);
});

test('catalogue validation rejects empty, oversized, duplicate, and untrusted resource lists', () => {
  assert.equal(isResourceCatalogue({ resources: [resource] }), true);
  assert.equal(isResourceCatalogue({ resources: [] }), false);
  assert.equal(isResourceCatalogue({ resources: [resource, resource] }), false);
  assert.equal(isResourceCatalogue({ resources: [{ ...resource, url: 'https://example.com/private' }] }), false);
});

test('resource search and categories follow the active language and status filter', () => {
  const archive = { ...resource, id: 'old-plan', title: 'Oud plan', category: 'History', category_nl: 'Archief', status: 'archive' };
  assert.deepEqual(filterResources([resource, archive], { query: 'bedrijfs', locale: 'nl' }).map(item => item.id), ['business-plan']);
  assert.deepEqual(filterResources([resource, archive], { query: 'business', locale: 'en' }).map(item => item.id), ['business-plan']);
  assert.deepEqual(filterResources([resource, archive], { category: 'Archief', status: 'archive', locale: 'nl' }).map(item => item.id), ['old-plan']);
});
