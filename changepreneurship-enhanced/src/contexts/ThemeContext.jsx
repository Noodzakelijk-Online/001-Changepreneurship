import React, { createContext, useCallback, useContext, useEffect, useState } from 'react'
import {
  THEME_OBSIDIAN,
  THEME_STORAGE_KEY,
  applyDocumentTheme,
  resolveInitialTheme,
  toggleThemeValue,
} from './themeState.js'

const ThemeContext = createContext(null)

function readInitialTheme() {
  const storage = typeof window !== 'undefined' ? window.localStorage : null
  const initial = resolveInitialTheme(storage)
  if (typeof document !== 'undefined') {
    applyDocumentTheme(initial, document)
  }
  return initial
}

export function ThemeProvider({ children }) {
  const [theme, setTheme] = useState(readInitialTheme)

  useEffect(() => {
    if (typeof document !== 'undefined') {
      applyDocumentTheme(theme, document)
    }
    try {
      window.localStorage?.setItem(THEME_STORAGE_KEY, theme)
    } catch {
      // Ignore storage persistence errors
    }
  }, [theme])

  const toggleTheme = useCallback(() => {
    setTheme(current => toggleThemeValue(current))
  }, [])

  return (
    <ThemeContext.Provider
      value={{
        theme,
        isObsidian: theme === THEME_OBSIDIAN,
        setTheme,
        toggleTheme,
      }}
    >
      {children}
    </ThemeContext.Provider>
  )
}

// eslint-disable-next-line react-refresh/only-export-components
export function useTheme() {
  const ctx = useContext(ThemeContext)
  if (!ctx) {
    return {
      theme: THEME_OBSIDIAN,
      isObsidian: true,
      setTheme: () => {},
      toggleTheme: () => {},
    }
  }
  return ctx
}
