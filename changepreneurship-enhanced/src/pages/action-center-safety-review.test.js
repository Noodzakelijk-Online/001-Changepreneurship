import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const source = readFileSync(new URL('./ActionCenterPage.jsx', import.meta.url), 'utf8')
  .replace(/\r\n/g, '\n');
const queueHelperStart = source.indexOf('function isQueueOnlyExecution(');
const queueHelperEnd = source.indexOf('\n}\n', queueHelperStart) + 3;
const isQueueOnlyExecution = Function(`${source.slice(queueHelperStart, queueHelperEnd)}; return isQueueOnlyExecution`)();
const bannerHelperStart = source.indexOf('function postApprovalStateAfterExecution(');
const bannerHelperEnd = source.indexOf('\n}\n', bannerHelperStart) + 3;
const postApprovalStateAfterExecution = Function(`
  ${source.slice(queueHelperStart, queueHelperEnd)}
  ${source.slice(bannerHelperStart, bannerHelperEnd)}
  return postApprovalStateAfterExecution
`)();
const approveHandlerStart = source.indexOf('async function submitApproval()');
const approveHandlerEnd = source.indexOf(
  '\n  async function submitExecution()',
  approveHandlerStart,
);
const approveHandler = source.slice(approveHandlerStart, approveHandlerEnd);

assert.match(source, /action\.requires_approval && isPending/);
assert.match(source, /action\.rationale && \(/);
assert.match(source, /action\.action_data && Object\.keys\(action\.action_data\)\.length > 0/);
assert.match(source, /function emailReviewPayload\(action\)/);
assert.match(source, /data\.recipient_email/);
assert.match(source, /data\.subject/);
assert.match(source, /data\.message_body/);
assert.match(source, /data-testid="email-payload-review"/);
assert.match(source, /checked=\{emailPayloadAcknowledged\}/);
assert.match(source, /acknowledged_content_hash: emailReview\.contentHash/);
assert.match(source, /disabled=\{approving \|\| !reviewEligibility\.canApprove \|\| \(emailReview && !emailPayloadAcknowledged\)\}/);
assert.match(source, /disabled=\{executing \|\| \(emailReview && !emailPayloadAcknowledged\)\}/);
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
assert.match(source, /function statusLabel\(meta, status, t\)/);
assert.match(source, /if \(!meta\.labelKey\) return meta\.fallbackLabel \|\| status/);
assert.match(source, /const translated = t\(meta\.labelKey\)/);
assert.match(source, /translated === meta\.labelKey[\s\S]*meta\.fallbackLabel \|\| status/);
assert.match(source, /\{statusLabel\(m, status, t\)\}/);
assert.match(source, /<option key=\{status\} value=\{status\}>\{statusLabel\(meta, status, t\)\}<\/option>/);
assert.match(source, /const activeHistory = history\.filter\(a =>[\s\S]*a\.approval_status !== 'REVIEWED'/);
assert.match(source, /if \(Number\.isInteger\(historyData\.page\) && historyData\.page !== historyPage\)/);
assert.match(source, /t\('action\.delivery\.sandbox'\)/);
assert.match(source, /t\('action\.delivery\.emailSent'\)/);
assert.match(source, /t\('action\.delivery\.verify'\)/);
assert.match(source, /action\.result_data\.delivery_status === 'AMBIGUOUS'/);
assert.match(source, /const requiresManualResolution = action\.result_data\?\.delivery_status === 'AMBIGUOUS'/);
assert.doesNotMatch(source, /requiresManualResolution =[^\n]*requires_manual_resolution/);
assert.match(source, /action\.failure_reason \|\| action\.result_data\?\.reason/);
assert.match(source, /\/resolve-ambiguous-delivery/);
assert.match(source, /resolveAmbiguousDelivery\('DELIVERED'\)/);
assert.match(source, /resolveAmbiguousDelivery\('NOT_DELIVERED'\)/);
assert.match(source, /checked=\{resolutionVerified\}/);
assert.match(source, /disabled=\{!resolutionVerified \|\| resolvingDelivery\}/);
for (const sandboxKey of [
  'sandboxTitle',
  'verifySandboxBeforeRetry',
  'sandboxVerifiedCheckbox',
  'sandboxNotePlaceholder',
  'sandboxDelivered',
  'sandboxNotDelivered',
]) {
  assert.match(source, new RegExp(`action\\.resolution\\.${sandboxKey}`));
}
assert.match(source, /timeAgo\(action\.proposed_at, t\)/);
assert.match(source, /const \[loadFailures, setLoadFailures\]\s*= useState\(\[\]\)/);
assert.match(source, /sourceResults[\s\S]*\.filter\(source => source\.result\.status !== 'fulfilled' \|\| !source\.result\.value\?\.success\)[\s\S]*\.map\(\(\{ id, labelKey \}\) => \(\{ id, labelKey \}\)\)/);
assert.match(source, /action\.error\.partialLoad/);
assert.match(source, /pendingLoadFailed && pendingCount === 0/);
assert.match(source, /loading && pendingCount === 0/);
assert.match(source, /historyLoadFailed && activeHistory\.length === 0/);
assert.match(source, /const \[mutationError, setMutationError\] = useState\(''\)/);
assert.match(source, /const \[mutationFailureAlert, setMutationFailureAlert\] = useState\(''\)/);
assert.match(source, /if \(!result\.success\) reportMutationFailure\(result\)/);
assert.match(approveHandler, /\/approve/);
assert.doesNotMatch(approveHandler, /\/execute/);
assert.match(source, /role="alert"[\s\S]*\{mutationError\}/);
assert.match(source, /role="alert"[\s\S]*\{mutationFailureAlert\}/);
assert.match(source, /onMutationFailure=\{setMutationFailureAlert\}/);
assert.match(source, /onMutationFailure\?\.\(message\)/);
assert.match(source, /COMMITMENT_CONFIRMATION_REQUIRED/);
assert.match(source, /\/v1\/commitment-gates\/\$\{action\.id\}\/confirm/);
assert.match(source, /disclosure_version: COMMITMENT_DISCLOSURE_VERSION/);
assert.match(source, /role="alertdialog" aria-modal="true"/);
assert.match(source, /disabled=\{!acknowledged \|\| saving\}/);
assert.equal(isQueueOnlyExecution({ data: { approval_status: 'APPROVED' } }), true);
assert.equal(isQueueOnlyExecution({ data: { execution_status: 'EXECUTING' } }), true);
assert.equal(isQueueOnlyExecution({ data: { action: { approval_status: 'EXECUTED' } } }), false);
assert.equal(postApprovalStateAfterExecution({ success: true, data: { approval_status: 'EXECUTING' } }), null);
assert.equal(postApprovalStateAfterExecution({ success: true, data: { action: { approval_status: 'EXECUTED' } } }), null);
assert.equal(postApprovalStateAfterExecution({ success: true, data: { action: { approval_status: 'MANUAL_SEND_REQUIRED' } } }), null);
assert.equal(postApprovalStateAfterExecution({ success: false, error: 'failed' }), undefined);
assert.deepEqual(
  postApprovalStateAfterExecution({
    success: true,
    data: { post_approval_state: { status: 'OUTCOME_RECORDING_REQUIRED' } },
  }),
  { status: 'OUTCOME_RECORDING_REQUIRED' },
);
assert.match(source, /setPostApprovalState\(postApprovalStateAfterExecution\(result\)\)/);
assert.match(source, /if \(action\.approval_status !== 'APPROVED' \|\| action\.queued_at\) \{\s*setPostApprovalState\(null\)/);
assert.doesNotMatch(source, /set[A-Za-z]*\([^)]*approval_status:\s*['"]EXECUTED['"]/);
assert.equal(source.match(/<MentorSearchPanel/g)?.length, 1);
assert.match(source, /<MentorSearchPanel[\s\S]*onRefresh=\{load\}/);
