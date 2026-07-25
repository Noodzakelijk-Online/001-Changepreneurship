import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const source = readFileSync(new URL('./ActionCenterPage.jsx', import.meta.url), 'utf8');

assert.match(source, /action\.requires_approval && isPending/);
assert.match(source, /action\.rationale && \(/);
assert.match(source, /action\.action_data && Object\.keys\(action\.action_data\)\.length > 0/);
assert.match(source, /\{isApproved && \([\s\S]*?onClick=\{handleExecute\}/);

const executeIndex = source.indexOf('onClick={handleExecute}');
assert.ok(executeIndex > source.lastIndexOf('{isApproved && (', executeIndex));
assert.ok(executeIndex > source.lastIndexOf('{isPending && (', executeIndex));

assert.match(source, /setTimeout\(\(\) => \{\s*setDebouncedHistorySearch\(historySearch\)\s*\}, 300\)/);
assert.match(source, /\[historyPage, debouncedHistorySearch, historySort, historyStatus\]/);
assert.match(source, /const historyLoadSequence = useRef\(0\)/);
assert.match(source, /if \(requestSequence !== historyLoadSequence\.current\) return/);
assert.match(source, /const HISTORY_STATUS_META = Object\.fromEntries\([\s\S]*status !== 'PROPOSED'/);
assert.match(source, /Object\.entries\(HISTORY_STATUS_META\)\.map/);
assert.match(source, /const activeHistory = history\.filter\(a =>[\s\S]*a\.approval_status !== 'REVIEWED'/);
assert.match(source, /if \(Number\.isInteger\(historyData\.page\) && historyData\.page !== historyPage\)/);
