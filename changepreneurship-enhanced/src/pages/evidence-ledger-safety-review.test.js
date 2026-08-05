import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const source = readFileSync(new URL('./EvidenceLedgerPage.jsx', import.meta.url), 'utf8');

assert.match(source, /const loadSequence = useRef\(0\)/);
assert.match(source, /if \(sequence !== loadSequence\.current\) return/);
assert.match(source, /const canonicalPage = evResp\.data\?\.page/);
assert.match(source, /if \(Number\.isInteger\(canonicalPage\) && canonicalPage !== page\) \{\s*setPage\(canonicalPage\)/);
assert.match(source, /if \(!evResp\.success\) \{\s*setListError/);
assert.match(source, /setSummary\(evResp\.data\?\.summary \|\| null\)/);
assert.match(source, /setGaps\(evResp\.data\?\.gaps \|\| null\)/);
assert.doesNotMatch(source, /apiService\.get\('\/v1\/evidence\/gaps'/);
assert.match(source, /summary\?\.stale_count/);
assert.match(source, /summary\?\.fresh_count/);
assert.doesNotMatch(source, /\/v1\/evidence\/\$\{entry\.id\}\/validate/);
assert.doesNotMatch(source, /Who validated this evidence/);
assert.doesNotMatch(source, /entry\.externally_validated/);
assert.match(source, /summary\?\.total \?\? '—'/);
assert.match(source, /Ledger totals, entries, and guidance are unavailable/);
assert.match(source, /The existing ledger snapshot and guidance may be out of date/);
assert.match(source, /hasActiveFilters \? 'No evidence matches these filters' : 'No evidence items yet'/);
