export const MAX_RESUME_BYTES = 5 * 1024 * 1024

function feedback(fields) {
  return {
    safeToRetry: false,
    requiresManualAction: false,
    clearFile: false,
    ...fields,
  }
}

export function validateResumeFile(file) {
  if (!file) {
    return feedback({
      kind: 'file_required',
      tone: 'error',
      title: 'Choose a resume first',
      message: 'No file is selected.',
      nextAction: 'Choose a PDF or TXT file no larger than 5 MB, then analyze it.',
      safeToRetry: true,
    })
  }

  const extension = file.name?.split('.').pop()?.toLowerCase()
  if (!['pdf', 'txt'].includes(extension)) {
    return feedback({
      kind: 'invalid_type',
      tone: 'error',
      title: 'Choose a PDF or TXT file',
      message: 'This file type is not supported.',
      nextAction: 'Export the resume as PDF or plain text, then choose the new file.',
      safeToRetry: true,
      clearFile: true,
    })
  }

  if (!Number.isFinite(file.size) || file.size <= 0 || file.size > MAX_RESUME_BYTES) {
    return feedback({
      kind: 'invalid_size',
      tone: 'error',
      title: 'Choose a file no larger than 5 MB',
      message: 'The selected file is empty or exceeds the upload limit.',
      nextAction: 'Create a smaller PDF or TXT file, then choose that replacement.',
      safeToRetry: true,
      clearFile: true,
    })
  }

  return null
}

export function buildResumeImportFeedback(result) {
  if (result?.success) {
    return feedback({
      kind: 'success',
      tone: 'success',
      title: 'Resume analysis saved',
      message: 'The extracted signals and analysis are now stored in your profile.',
      nextAction: 'Review Extracted Signals and Analysis Summary below before using them in your venture decisions. No extra profile save is needed for this import.',
      clearFile: true,
    })
  }

  const status = Number.isInteger(result?.status) ? result.status : null
  const error = typeof result?.error === 'string' && result.error.trim()
    ? result.error.trim()
    : null

  if (status === 401) {
    return feedback({
      kind: 'session',
      tone: 'error',
      title: 'Sign in before importing',
      message: 'Your session ended before the resume could be processed.',
      nextAction: 'Sign in again, return to Your background, and choose the file again.',
      requiresManualAction: true,
      clearFile: true,
    })
  }

  if (status === 400 || status === 413) {
    return feedback({
      kind: 'validation',
      tone: 'error',
      title: status === 413 ? 'The resume is too large' : 'The resume could not be read',
      message: error || 'The server rejected this file before importing it.',
      nextAction: 'Choose a readable PDF or TXT file no larger than 5 MB. It is safe to try the replacement file.',
      safeToRetry: true,
      clearFile: true,
    })
  }

  if (status === 422) {
    return feedback({
      kind: 'scanner_blocked',
      tone: 'error',
      title: 'The file did not pass the safety scan',
      message: error || 'The file was blocked before any resume data was imported.',
      nextAction: 'Do not retry the same file. Create a clean PDF or TXT export from a trusted source, scan it locally, and choose that replacement.',
      requiresManualAction: true,
      clearFile: true,
    })
  }

  if (status === 503) {
    return feedback({
      kind: 'scanner_unavailable',
      tone: 'warning',
      title: 'The safety scanner is temporarily unavailable',
      message: error || 'No resume data was imported because the required scanner could not be reached.',
      nextAction: 'Keep this file and retry later. If the scanner remains unavailable, contact support.',
      safeToRetry: true,
    })
  }

  if (status === null) {
    return feedback({
      kind: 'ambiguous_network',
      tone: 'warning',
      title: 'Import status could not be confirmed',
      message: 'The connection ended before the server response arrived. The analysis may already have been saved.',
      nextAction: 'Reload this page and check Extracted Signals and Analysis Summary before uploading again. Retry only if they did not update.',
      requiresManualAction: true,
      actionLabel: 'Reload and check import status',
    })
  }

  return feedback({
    kind: 'server_error',
    tone: 'error',
    title: 'The resume was not imported',
    message: error || 'The server returned an error before confirming the import.',
    nextAction: 'It is safe to retry once. If the same error returns, contact support instead of repeating the upload.',
    safeToRetry: true,
  })
}
