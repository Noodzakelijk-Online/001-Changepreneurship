import { useEffect, useRef } from 'react'
import { Link, useLocation } from 'react-router'
import { Bell, ChevronRight, Moon, Sun } from 'lucide-react'
import { useI18n } from '../../contexts/I18nContext.jsx'
import { useTheme } from '../../contexts/ThemeContext.jsx'
import { actionNavigation, accountNavigation, displayText, experienceRoute, pathMatches } from '../../lib/experienceNavigation.js'
import { prefetchRoute } from '../../lib/routePrefetch.js'

export default function WorkspaceHeader() {
  const { pathname } = useLocation()
  const { locale, setLocale } = useI18n()
  const { isObsidian, toggleTheme } = useTheme()
  const previousPath = useRef(pathname)
  const title = experienceRoute(pathname, locale)
  const tabs = actionNavigation.some(item => pathMatches(pathname, item.path)) ? actionNavigation
    : accountNavigation.some(item => pathMatches(pathname, item.path)) ? accountNavigation : []

  useEffect(() => {
    document.title = `${title} · Changepreneurship`
    if (previousPath.current !== pathname) {
      previousPath.current = pathname
      document.getElementById('workspace-content')?.focus({ preventScroll: true })
      window.scrollTo({ top: 0, behavior: 'instant' })
    }
  }, [pathname, title])

  return <>
    <header className="cp-workspace-header">
      <nav aria-label={displayText(locale, 'Je bent hier', 'You are here')} className="cp-breadcrumb">
        <Link to="/dashboard" onMouseEnter={() => prefetchRoute('/dashboard')} onFocus={() => prefetchRoute('/dashboard')}>{displayText(locale, 'Werkruimte', 'Workspace')}</Link>
        <ChevronRight aria-hidden="true" size={14} />
        <span aria-current="page">{title}</span>
      </nav>
      <div className="cp-workspace-controls">
        <button
          type="button"
          onClick={toggleTheme}
          aria-pressed={isObsidian}
          aria-label={displayText(
            locale,
            isObsidian ? 'Schakel naar lichte modus' : 'Schakel naar Obsidian Navy modus',
            isObsidian ? 'Switch to Light mode' : 'Switch to Obsidian Navy mode',
          )}
          className="cp-theme-toggle"
        >
          {isObsidian ? <Moon aria-hidden="true" size={14} /> : <Sun aria-hidden="true" size={14} />}
          <span>{isObsidian ? 'Obsidian' : 'Light'}</span>
        </button>
        <label className="cp-language-control">
          <span className="sr-only">{displayText(locale, 'Taal', 'Language')}</span>
          <select value={locale} onChange={event => setLocale(event.target.value)}>
            <option value="nl">NL</option><option value="en">EN</option>
          </select>
        </label>
        <Link to="/notifications" onMouseEnter={() => prefetchRoute('/notifications')} onFocus={() => prefetchRoute('/notifications')} className="cp-icon-button" aria-label={displayText(locale, 'Meldingen', 'Notifications')}><Bell aria-hidden="true" size={20} /></Link>
      </div>
    </header>
    {tabs.length > 0 && <nav className="cp-context-tabs" aria-label={displayText(locale, 'In dit onderdeel', 'In this area')}>
      {tabs.map(item => <Link key={item.path} to={item.path} aria-current={pathMatches(pathname, item.path) ? 'page' : undefined} onMouseEnter={() => prefetchRoute(item.path)} onFocus={() => prefetchRoute(item.path)}>{displayText(locale, item.nl, item.en)}</Link>)}
    </nav>}
  </>
}
