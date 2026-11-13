/** Task-oriented navigation: four primary tasks and optional supporting tools. */
import { useCallback, useEffect, useRef, useState } from 'react'
import { Link, useLocation, useNavigate } from 'react-router'
import { ArrowUpRight, Building2, CheckSquare2, ChevronDown, CircleHelp, ClipboardList, Compass, ExternalLink, Files, Flag, History, House, Layers, Lightbulb, LogOut, Menu, Network, Settings, Sparkles, Target, UserRound, UsersRound, Wallet, X } from 'lucide-react'
import { useAuth } from '../../contexts/AuthContext'
import { useI18n } from '../../contexts/I18nContext.jsx'
import { useVentureState } from '../../contexts/VentureStateContext' // Sprint E5

import { accountNavigation, displayText, navigationIsActive, primaryNavigation, supportNavigation, toolNavigation, visibleToolNavigation } from '../../lib/experienceNavigation.js'
import { prefetchRoute } from '../../lib/routePrefetch.js'

const navigationIcons = { home: House, route: ClipboardList, layers: Layers, check: CheckSquare2, profile: Target, compass: Compass, building: Building2, sparkles: Sparkles, lightbulb: Lightbulb, network: Network, flag: Flag, help: CircleHelp, history: History, files: Files, external: ExternalLink, team: UsersRound, settings: Settings, wallet: Wallet }
const focusableSelector = 'a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])'

export function ExperienceBrand({ compact = false }) {
  return <Link to="/dashboard" className="cp-experience-brand" aria-label="Changepreneurship">
    <span className="cp-brand-symbol"><ArrowUpRight size={23} strokeWidth={1.8} aria-hidden="true" /></span>
    <span><strong>Changepreneurship</strong>{!compact && <small>Venture-building simplified.</small>}</span>
  </Link>
}

function NavigationContents({ onNavigate, onLogout, user, locale, pathname, hasBlockers, moreOpen, setMoreOpen, visibleToolPaths, showLateStage, hasHiddenLateStage, onToggleLateStage, mobile = false }) {
  const renderItem = (item) => {
    if (visibleToolPaths && toolNavigation.includes(item) && !visibleToolPaths.has(item.path)) return null
    const Icon = navigationIcons[item.icon] || UserRound
    const active = navigationIsActive(item, pathname)
    return <Link
      key={item.path}
      to={item.path}
      className="cp-nav-item"
      aria-current={active ? 'page' : undefined}
      onClick={onNavigate}
      onMouseEnter={() => prefetchRoute(item.path)}
      onFocus={() => prefetchRoute(item.path)}
    >
      <Icon size={20} strokeWidth={1.8} aria-hidden="true" />
      <span>{displayText(locale, item.nl, item.en)}</span>
      {hasBlockers && ['/assessment', '/action-center'].includes(item.path) && <span className="cp-nav-attention" aria-label={displayText(locale, 'Aandacht nodig', 'Needs attention')} />}
    </Link>
  }
  const extraId = mobile ? 'mobile-extra-tools' : 'workspace-extra-tools'
  return <nav className="cp-navigation" aria-label={displayText(locale, 'Hoofdnavigatie', 'Main navigation')}>
    <div className="cp-navigation-brand"><ExperienceBrand /></div>
    <div className="cp-navigation-scroll">
      <div className="cp-primary-navigation">{primaryNavigation.map(renderItem)}</div>
      <div className="cp-extra-navigation">
        <button type="button" className="cp-nav-item cp-disclosure" aria-expanded={moreOpen} aria-controls={extraId} onClick={setMoreOpen}>
          <ChevronDown size={18} className={moreOpen ? 'cp-rotate' : ''} aria-hidden="true" />
          <span>{displayText(locale, 'Meer hulpmiddelen', 'More tools')}</span>
        </button>
        {moreOpen && <div id={extraId} className="cp-extra-links">
          {toolNavigation.map(renderItem)}
          {(hasHiddenLateStage || showLateStage) && (
            <button type="button" className="cp-nav-item cp-disclosure text-xs opacity-80" onClick={onToggleLateStage}>
              <span>{showLateStage ? displayText(locale, 'Verberg latere-fase tools', 'Hide late-stage tools') : displayText(locale, 'Toon latere-fase tools', 'Show late-stage tools')}</span>
            </button>
          )}
        </div>}
      </div>
    </div>
    <div className="cp-navigation-footer">
      {supportNavigation.map(renderItem)}
      <details className="cp-account-menu">
        <summary><span className="cp-avatar" aria-hidden="true">{(user?.username || user?.email || 'U').slice(0, 2).toUpperCase()}</span><span>{user?.username || displayText(locale, 'Mijn account', 'My account')}</span><ChevronDown size={16} aria-hidden="true" /></summary>
        <div>{accountNavigation.map(item => <Link key={item.path} to={item.path} onClick={onNavigate} onMouseEnter={() => prefetchRoute(item.path)} onFocus={() => prefetchRoute(item.path)}>{displayText(locale, item.nl, item.en)}</Link>)}<button type="button" onClick={onLogout}><LogOut size={16} aria-hidden="true" />{displayText(locale, 'Uitloggen', 'Sign out')}</button></div>
      </details>
    </div>
  </nav>
}

export default function SideNav() {
  const { user, logout, apiService } = useAuth()
  const { locale } = useI18n()
  const { pathname } = useLocation()
  const navigate = useNavigate()
  const { blockers, phaseGates } = useVentureState()
  const [mobileOpen, setMobileOpen] = useState(false)
  const [toolsChoice, setToolsChoice] = useState(null)
  const [lateStageManual, setLateStageManual] = useState(false)
  const triggerRef = useRef(null)
  const dialogRef = useRef(null)
  const closeRef = useRef(null)
  const closeMobile = useCallback(() => setMobileOpen(false), [])
  const isOperator = Boolean(user?.is_operator)
  const activeOnLateStage = toolNavigation.some(item => item.lateStageOnly && navigationIsActive(item, pathname))
  const lateStageUnlocked = Boolean(phaseGates?.business_prototype_testing && phaseGates.business_prototype_testing.locked === false)
  const showLateStage = lateStageManual || activeOnLateStage || lateStageUnlocked
  const visibleTools = visibleToolNavigation(toolNavigation, { isOperator, showLateStage })
  const visibleToolPaths = new Set(visibleTools.map(item => item.path))
  const hasHiddenLateStage = !showLateStage && toolNavigation.some(item => item.lateStageOnly)
  const moreOpen = toolsChoice?.path === pathname ? toolsChoice.open : visibleTools.some(item => navigationIsActive(item, pathname))
  const toggleMore = () => setToolsChoice({ path: pathname, open: !moreOpen })

  useEffect(() => {
    if (!mobileOpen) return undefined
    const originalFocus = document.activeElement
    const originalTrigger = triggerRef.current
    const main = document.getElementById('workspace-content')
    const originalInert = main?.inert ?? false
    const originalHidden = main?.getAttribute('aria-hidden')
    const originalOverflow = document.body.style.overflow
    if (main) { main.inert = true; main.setAttribute('aria-hidden', 'true') }
    document.body.style.overflow = 'hidden'
    const frame = requestAnimationFrame(() => closeRef.current?.focus())
    return () => {
      cancelAnimationFrame(frame)
      document.body.style.overflow = originalOverflow
      if (main) {
        main.inert = originalInert
        if (originalHidden == null) main.removeAttribute('aria-hidden')
        else main.setAttribute('aria-hidden', originalHidden)
      }
      const target = originalFocus?.isConnected ? originalFocus : originalTrigger
      requestAnimationFrame(() => target?.focus?.())
    }
  }, [mobileOpen])

  useEffect(() => {
    const desktop = matchMedia('(min-width: 900px)')
    const listener = (event) => { if (event.matches) closeMobile() }
    desktop.addEventListener('change', listener)
    return () => desktop.removeEventListener('change', listener)
  }, [closeMobile])

  const handleKeyDown = (event) => {
    if (event.key === 'Escape') { event.preventDefault(); closeMobile(); return }
    if (event.key !== 'Tab') return
    const items = [...(dialogRef.current?.querySelectorAll(focusableSelector) || [])].filter(item => item.getClientRects().length)
    const first = items[0]; const last = items.at(-1)
    if (!first) { event.preventDefault(); dialogRef.current?.focus(); return }
    if (event.shiftKey && (document.activeElement === first || !dialogRef.current?.contains(document.activeElement))) { event.preventDefault(); last.focus() }
    else if (!event.shiftKey && (document.activeElement === last || !dialogRef.current?.contains(document.activeElement))) { event.preventDefault(); first.focus() }
  }
  const handleLogout = async () => {
    closeMobile()
    const logoutSession = apiService.captureSession()
    const proceed = async () => {
      // Draft confirmation may outlive its initiating session.
      if (!apiService.isSessionCurrent(logoutSession)) return
      const result = await logout()
      if (result?.stale) return
      navigate('/login')
    }
    // Draft-owning pages may defer this explicit sign-out until the founder
    // chooses to discard. Session expiry itself is never blocked.
    const request = new CustomEvent('cp:request-sign-out', { cancelable: true, detail: { proceed } })
    if (window.dispatchEvent(request)) await proceed()
  }
  const navProps = {
    onNavigate: closeMobile,
    onLogout: handleLogout,
    user,
    locale,
    pathname,
    hasBlockers: blockers.length > 0,
    moreOpen,
    setMoreOpen: toggleMore,
    visibleToolPaths,
    showLateStage,
    hasHiddenLateStage,
    onToggleLateStage: () => setLateStageManual(v => !v),
  }

  return <>
    <aside className="cp-desktop-navigation"><NavigationContents {...navProps} /></aside>
    <div className="cp-mobile-navigation-bar">
      <button ref={triggerRef} type="button" className="cp-icon-button" aria-label={displayText(locale, 'Menu openen', 'Open navigation')} aria-expanded={mobileOpen} aria-controls="mobile-navigation-dialog" onClick={() => setMobileOpen(true)}><Menu aria-hidden="true" size={23} /></button>
      <ExperienceBrand compact />
    </div>
    {mobileOpen && <div className="cp-mobile-navigation-overlay">
      <div className="cp-mobile-navigation-backdrop" onMouseDown={closeMobile} aria-hidden="true" />
      <div ref={dialogRef} id="mobile-navigation-dialog" role="dialog" aria-modal="true" aria-label={displayText(locale, 'Navigatie', 'Navigation')} tabIndex={-1} onKeyDown={handleKeyDown} className="cp-mobile-navigation-dialog">
        <button ref={closeRef} type="button" className="cp-icon-button cp-mobile-close" aria-label={displayText(locale, 'Menu sluiten', 'Close navigation')} onClick={closeMobile}><X size={20} aria-hidden="true" /></button>
        <NavigationContents {...navProps} mobile />
      </div>
    </div>}
  </>
}
