import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const source = readFileSync(new URL('./EvidenceLedgerPage.jsx', import.meta.url), 'utf8');

assert.match(source, /const loadSequence = useRef\(0\)/);
assert.match(source, /if \(sequence !== loadSequence\.current\) return/);
assert.match(source, /const canonicalPage = evResp\.data\?\.page/);
assert.match(source, /if \(Number\.isInteger\(canonicalPage\) && canonicalPage !== page\) \{\s*setPage\(canonicalPage\)/);
