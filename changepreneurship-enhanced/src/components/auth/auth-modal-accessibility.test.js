import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const modal = readFileSync(new URL('./AuthModal.jsx', import.meta.url), 'utf8');
const landing = readFileSync(new URL('../LandingPage.jsx', import.meta.url), 'utf8');

assert.match(modal, /event\.key === ['"]Escape['"]/);
assert.match(modal, /document\.addEventListener\(['"]keydown['"]/);
assert.match(modal, /document\.removeEventListener\(['"]keydown['"]/);
assert.match(landing, /<AuthModal[\s\S]*initialMode=\{authModalMode\}/);

// Dismissal remains separate from entering the guarded app after real auth.
assert.match(modal, /const handleAuthenticated = \(\) =>/);
assert.match(modal, /canonicalInternalPath\(location\.state\?\.from\)/);
assert.match(modal, /hasPendingWorkspaceInvitation\(WORKSPACE_INVITATION_STORAGE_KEY\)/);
assert.match(modal, /navigate\(destination, \{ replace: true \}\)/);
assert.match(modal, /<LoginForm[^\n]*onClose=\{handleAuthenticated\}/);
assert.match(modal, /<RegisterForm[^\n]*onClose=\{handleAuthenticated\}/);
assert.match(modal, /onClick=\{onClose\}/);
assert.doesNotMatch(modal, /markOnboardingDone|loadOnboardingStatus|localStorage/);
assert.match(modal, /previouslyFocused\.isConnected/);
assert.match(modal, /sibling\.inert = true/);
assert.match(modal, /element\.inert = inert/);
assert.match(modal, /aria-describedby=\{`\$\{mode\}-dialog-description`\}/);
assert.match(modal, /lang=\{locale\}/);
