export const THEME_OBSIDIAN = 'obsidian'
export const THEME_LIGHT = 'light'
export const THEME_STORAGE_KEY = 'cp_theme'

export function resolveInitialTheme(storage) {
  try {
    const saved = storage?.getItem?.(THEME_STORAGE_KEY)
    if (saved === THEME_LIGHT) return THEME_LIGHT
    if (saved === THEME_OBSIDIAN) return THEME_OBSIDIAN
  } catch {
    // Ignore storage read failures in private/restricted browsers
  }
  return THEME_OBSIDIAN
}

export function toggleThemeValue(theme) {
  return theme === THEME_OBSIDIAN ? THEME_LIGHT : THEME_OBSIDIAN
}

export function applyDocumentTheme(theme, doc) {
  const root = doc?.documentElement
  if (!root) return
  if (theme === THEME_OBSIDIAN) {
    root.classList.add('dark', 'cp-obsidian')
    root.dataset.theme = THEME_OBSIDIAN
  } else {
    root.classList.remove('dark', 'cp-obsidian')
    root.dataset.theme = THEME_LIGHT
  }
}
