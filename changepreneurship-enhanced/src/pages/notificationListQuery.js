export function buildNotificationListQuery({
  before = null,
  limit = 25,
  unreadOnly = false,
} = {}) {
  const query = new URLSearchParams({ limit: String(limit) })
  if (before) query.set('before', String(before))
  if (unreadOnly) query.set('unread_only', 'true')
  return query.toString()
}
