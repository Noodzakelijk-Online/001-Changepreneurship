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

// A dialog description must resolve to visible copy rather than a missing ID.
for (const mode of ['login', 'register']) {
  const source = readFileSync(new URL(`./${mode === 'login' ? 'Login' : 'Register'}Form.jsx`, import.meta.url), 'utf8');
  assert.match(source, new RegExp(`id="${mode}-dialog-description"`));
  assert.match(source, /noValidate className="login-form"/);
  assert.match(source, /form\.elements\.namedItem\(firstInvalid\)\?\.focus\(\)/);
  assert.doesNotMatch(source, /bg-black\/50|text-white text-center/);
}
const registration = readFileSync(new URL('./RegisterForm.jsx', import.meta.url), 'utf8');
for (const field of ['username', 'email', 'password', 'confirmPassword']) {
  assert.match(registration, new RegExp(`aria-invalid=\\{Boolean\\(errors\\.${field}\\)\\}`));
}
assert.match(registration, /id="register-password-hint"/);
assert.match(registration, /formData\.username\.trim\(\)\.length < 3/);
assert.match(registration, /to="\/privacy-notice" className="login-link"/);
assert.match(registration, /className="login-input" required minLength=\{3\}/);
assert.match(registration, /className="login-input" required minLength=\{12\}/);
assert.match(modal, /className="auth-close"/);
assert.match(modal, /import ['"]\.\.\/\.\.\/pages\/LoginPage\.css['"]/);
assert.match(landing, /<nav aria-label=\{copy\.navigation\}/);
assert.match(landing, /<footer[\s\S]*\{copy\.disclaimer\}/);
