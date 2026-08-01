export const REMINDER_PAGE_SIZE = 50

export function buildReminderListQuery(cursor = null) {
  const query = new URLSearchParams({
    include_failed: 'true',
    limit: String(REMINDER_PAGE_SIZE),
  })
  if (cursor) query.set('cursor', cursor)
  return query.toString()
}

export function mergeReminderRecords(current, incoming) {
  const byId = new Map(current.map(reminder => [reminder.id, reminder]))
  for (const reminder of incoming) byId.set(reminder.id, reminder)
  return [...byId.values()].sort((left, right) =>
    new Date(left.due_at) - new Date(right.due_at)
    || Number(left.id) - Number(right.id))
}

export function reminderOperationForPayload(
  current,
  payload,
  createOperationId = () => globalThis.crypto.randomUUID(),
) {
  const payloadSignature = JSON.stringify([
    payload.title,
    payload.due_at,
    payload.recurrence_seconds ?? null,
  ])
  if (current?.payloadSignature === payloadSignature) return current
  return { operationId: createOperationId(), payloadSignature }
}
