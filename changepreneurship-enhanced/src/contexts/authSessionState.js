export function resolveSessionVerification(result) {
  if (result?.success && result.data?.user?.id) {
    return { status: 'authenticated', user: result.data.user }
  }
  if (result?.status === 401) return { status: 'invalid', user: null }
  return { status: 'unavailable', user: null }
}
