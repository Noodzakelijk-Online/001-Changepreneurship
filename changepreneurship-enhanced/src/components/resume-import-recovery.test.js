import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'

import {
  buildResumeImportFeedback,
  MAX_RESUME_BYTES,
  validateResumeFile,
} from './resumeImportRecovery.js'

const profileSource = readFileSync(new URL('./ProfileSettings.jsx', import.meta.url), 'utf8')

test('client validation explains the replacement file that is safe to retry', () => {
  const wrongType = validateResumeFile({ name: 'resume.docx', size: 1200 })
  const tooLarge = validateResumeFile({ name: 'resume.pdf', size: MAX_RESUME_BYTES + 1 })

  assert.equal(wrongType.kind, 'invalid_type')
  assert.equal(wrongType.safeToRetry, true)
  assert.equal(wrongType.clearFile, true)
  assert.match(wrongType.nextAction, /PDF or plain text/i)
  assert.equal(tooLarge.kind, 'invalid_size')
  assert.match(tooLarge.nextAction, /smaller PDF or TXT/i)
})

test('successful analysis points to reviewing the already-persisted import', () => {
  const result = buildResumeImportFeedback({ success: true })

  assert.equal(result.kind, 'success')
  assert.match(result.message, /stored in your profile/i)
  assert.match(result.nextAction, /Extracted Signals and Analysis Summary/i)
  assert.match(result.nextAction, /No extra profile save is needed/i)
  assert.doesNotMatch(result.nextAction, /Save Changes/)
})

test('validation and scanner failures distinguish replacement from later retry', () => {
  const validation = buildResumeImportFeedback({
    success: false,
    status: 400,
    error: 'Could not process the uploaded resume',
  })
  const blocked = buildResumeImportFeedback({
    success: false,
    status: 422,
    error: 'Uploaded file failed the safety scan',
  })
  const unavailable = buildResumeImportFeedback({
    success: false,
    status: 503,
    error: 'Upload safety scanner is unavailable',
  })

  assert.equal(validation.safeToRetry, true)
  assert.equal(validation.clearFile, true)
  assert.match(validation.nextAction, /replacement file/i)
  assert.equal(blocked.safeToRetry, false)
  assert.equal(blocked.requiresManualAction, true)
  assert.match(blocked.nextAction, /Do not retry the same file/i)
  assert.match(blocked.nextAction, /scan it locally/i)
  assert.equal(unavailable.safeToRetry, true)
  assert.equal(unavailable.clearFile, false)
  assert.match(unavailable.nextAction, /retry later/i)
})

test('ambiguous network outcome blocks duplicate work until profile reload', () => {
  const result = buildResumeImportFeedback({
    success: false,
    error: 'Failed to fetch',
  })

  assert.equal(result.kind, 'ambiguous_network')
  assert.equal(result.safeToRetry, false)
  assert.equal(result.requiresManualAction, true)
  assert.match(result.message, /may already have been saved/i)
  assert.match(result.nextAction, /Reload this page/i)
  assert.match(result.nextAction, /Retry only if they did not update/i)
})

test('ProfileSettings renders structured feedback and blocks ambiguous re-upload', () => {
  assert.match(profileSource, /buildResumeImportFeedback\(result\)/)
  assert.match(profileSource, /resumeFeedback\?\.kind === 'ambiguous_network'/)
  assert.match(profileSource, /if \(resumeFeedback\?\.kind === 'ambiguous_network'\) \{[\s\S]*?return;/)
  assert.match(profileSource, /data-testid=\{`resume-import-feedback-\$\{resumeFeedback\.kind\}`\}/)
  assert.match(profileSource, /globalThis\.location\?\.reload\(\)/)
})

test('background page uses the real account route instead of an unsupported profile save', () => {
  assert.match(profileSource, /to="\/account-settings"/)
  assert.match(profileSource, /<h1>/)
  assert.doesNotMatch(profileSource, /updateEntrepreneurProfile\(|Profile updated successfully/)
  assert.match(profileSource, /Earlier notes from this session/)
  assert.match(profileSource, /profileLoadError && <div role="alert"/)
})
