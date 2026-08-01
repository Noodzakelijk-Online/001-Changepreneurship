const VALIDATION_ORIGIN = 'https://changepreneurship.invalid'
const ENCODED_UNSAFE_PATH_CHARACTERS = /%(?:0[0-9a-f]|1[0-9a-f]|5c|7f)/i

function containsUnsafePathCharacter(value) {
  return Array.from(value).some((character) => {
    const codePoint = character.codePointAt(0)
    return character === '\\' || codePoint <= 0x1f || codePoint === 0x7f
  })
}

export function canonicalInternalPath(value) {
  if (
    typeof value !== 'string'
    || !value.startsWith('/')
    || value.startsWith('//')
    || containsUnsafePathCharacter(value)
    || ENCODED_UNSAFE_PATH_CHARACTERS.test(value)
  ) {
    return null
  }

  try {
    const parsed = new URL(value, VALIDATION_ORIGIN)
    if (parsed.origin !== VALIDATION_ORIGIN) return null
    return `${parsed.pathname}${parsed.search}${parsed.hash}`
  } catch {
    return null
  }
}

export function notificationInternalPath(data) {
  return canonicalInternalPath(data?.path || data?.href || data?.route)
}
