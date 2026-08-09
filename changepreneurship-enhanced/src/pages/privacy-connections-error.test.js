import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const source = readFileSync(new URL('./PrivacyPage.jsx', import.meta.url), 'utf8');

assert.match(source, /setConnections\(null\)/);
assert.match(source, /setConnectionsError\(res\.error \|\| 'Connected accounts could not be loaded\.'\)/);
assert.match(source, /connectionsError \? \(/);
assert.match(source, /<div role="alert"/);
assert.match(source, /onClick=\{\(\) => loadConnections\(failedConnectionsPage \?\? connectionsPage\)\}/);
assert.match(source, /aria-label="Back to account settings"/);
assert.match(source, /max-w-2xl mx-auto pl-16 pr-4 sm:px-6/);
assert.match(source, /htmlFor="delete-account-confirmation"/);
assert.match(source, /id="delete-account-confirmation"/);
