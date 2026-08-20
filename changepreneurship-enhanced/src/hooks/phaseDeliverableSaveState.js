export function mergePhaseSaveStates(baseSaveState, syncSaveState) {
  if (baseSaveState?.status === 'error' || syncSaveState?.status === 'error') {
    return {
      status: 'error',
      error: baseSaveState?.error || syncSaveState?.error || 'Your latest answer is not saved yet.',
    }
  }
  if (baseSaveState?.status === 'saving' || syncSaveState?.status === 'saving') {
    return { status: 'saving' }
  }
  if (baseSaveState?.status === 'local') return baseSaveState
  if (baseSaveState?.status === 'saved' && syncSaveState?.status === 'saved') {
    return { status: 'saved' }
  }
  return baseSaveState || syncSaveState || { status: 'idle' }
}
