/** Legacy progress display only; required-answer and server-completion gates are separate. */
export function sectionProgressFromResponses(sections, responses = {}) {
  return Object.fromEntries(sections.filter(section => section.questions).map(section => {
    const answered = Object.keys(responses[section.id] || {}).length
    const total = section.questions.length
    return [section.id, total > 0 ? Math.round((answered / total) * 100) : 0]
  }))
}

export function needsProgressUpdate(storedProgress, displayedProgress) {
  return storedProgress !== displayedProgress
}
