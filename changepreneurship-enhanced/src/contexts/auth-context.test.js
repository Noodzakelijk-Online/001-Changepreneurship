import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const source = readFileSync(new URL('./AuthContext.jsx', import.meta.url), 'utf8');
const apiSource = readFileSync(new URL('../services/api.js', import.meta.url), 'utf8');

assert.ok(!source.includes('BYPASS_AUTH'));
assert.ok(!source.includes('demo@changepreneurship.com'));
assert.doesNotMatch(source, /401\|unauthorized\|expired\|invalid/);
assert.doesNotMatch(apiSource, /Auto-verify session on initialization/);
assert.match(source, /resolveSessionVerification\(result\)/);
assert.match(source, /setSessionVerificationError\(true\)/);
assert.match(source, /retrySessionVerification: verifyStoredSession/);
assert.match(source, /setIsAuthenticated\(false\);[\s\S]*setSessionVerificationError\(true\)/);
assert.match(source, /window\.addEventListener\(SESSION_INVALIDATED_EVENT, handleSessionInvalidated\)/);
assert.match(source, /window\.removeEventListener\(SESSION_INVALIDATED_EVENT, handleSessionInvalidated\)/);
assert.match(source, /const requestSession = apiService\.captureSession\(\)/);
assert.match(source, /apiService\.handleResponse\(response, requestSession, config\.method\)/);
assert.doesNotMatch(source, /if \(response\.status === 401\)[\s\S]*await logout\(\)/);

const appSource = readFileSync(new URL('../App.jsx', import.meta.url), 'utf8');
assert.match(appSource, /function SessionVerificationUnavailable/);
assert.match(appSource, /sessionVerificationError/);
assert.match(appSource, /<SessionVerificationUnavailable onRetry=\{retrySessionVerification\}/);
