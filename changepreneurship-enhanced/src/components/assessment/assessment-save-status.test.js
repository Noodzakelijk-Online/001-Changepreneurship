import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const context = readFileSync(new URL('../../contexts/AssessmentContext.jsx', import.meta.url), 'utf8');
const coordinator = readFileSync(new URL('../../contexts/assessmentSaveCoordinator.js', import.meta.url), 'utf8');
const shell = readFileSync(new URL('./AssessmentShell.jsx', import.meta.url), 'utf8');
const questionView = readFileSync(new URL('../QuestionView.jsx', import.meta.url), 'utf8');

assert.match(context, /const \[saveStates, setSaveStates\] = useState\(\{\}\)/);
assert.match(context, /createAssessmentSaveCoordinator/);
assert.match(context, /const retryFailedSaves = \(phase\)/);
assert.match(context, /const queueResponseSave = \(request\)/);
assert.match(context, /saveCoordinatorRef\.current\.hasOutstanding\(phase\)/);
assert.match(context, /const clearSaveTracking = useCallback\(\(ownerId = null\) =>/);
assert.match(coordinator, /latestRequestIds\[phase\]\[key\] = requestId/);
assert.match(coordinator, /requestOrStamp\?\.ownerId === ownerId/);
assert.match(shell, /assessment\.save\.error/);
assert.match(shell, /assessment\.save\.retry/);
assert.doesNotMatch(shell, /Progress saved automatically/);
assert.match(questionView, /if \(!response\.ok\) throw new Error/);
assert.match(questionView, /setStatus\("error"\)/);
assert.match(questionView, /t\('assessment\.save\.error'\)/);
assert.match(questionView, /t\('assessment\.save\.retry'\)/);
