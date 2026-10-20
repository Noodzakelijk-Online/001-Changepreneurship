/** Task-oriented navigation: four primary tasks and optional supporting tools. */
import { useCallback, useEffect, useRef, useState } from 'react'
import { Link, useLocation, useNavigate } from 'react-router'
import { ArrowUpRight, Bell, Blocks, Brain, Building2, CheckSquare2, ChevronDown, ChevronRight, CircleHelp, ClipboardList, Compass, ExternalLink, Files, Flag, FlaskConical, History, House, LayoutDashboard, Layers, Lightbulb, ListChecks, LogOut, Map, Menu, Network, Plug, Settings, Shield, Sparkles, Target, TrendingUp, Trophy, UserRound, Users, UsersRound, Wallet, X, Zap } from 'lucide-react'
import { useAuth } from '../../contexts/AuthContext'
import { useI18n } from '../../contexts/I18nContext.jsx'
import { useVentureState } from '../../contexts/VentureStateContext' // Sprint E5

const NAV_GROUPS = [
  {
    labelKey: 'nav.group.journey',
    items: [
      { labelKey: 'nav.dashboard',          path: '/dashboard',        icon: LayoutDashboard },
      { labelKey: 'nav.assessment',         path: '/assessment',       icon: ClipboardList   },
      { labelKey: 'nav.ventureProfile',     path: '/venture-profile',  icon: Target          },
      { labelKey: 'nav.financialRecords',   path: '/financial-records', icon: Wallet          },
      { labelKey: 'nav.strategyEngine',     path: '/strategy-engine',      icon: Map             },
      { labelKey: 'nav.ventureBuilder',     path: '/venture-builder',      icon: Blocks          },
      { labelKey: 'nav.ventureEnvironment', path: '/venture-environment',  icon: Building2       }, // TASK-07
      { labelKey: 'nav.postJourney',        path: '/post-journey',         icon: Trophy          },
    ],
  },
  {
    labelKey: 'nav.group.tools',
    items: [
      { labelKey: 'nav.actionCenter',      path: '/action-center',   icon: Zap             },
      { labelKey: 'nav.evidenceLedger',    path: '/evidence-ledger', icon: FlaskConical    }, // Sprint E3
      { labelKey: 'nav.assumptionTracker', path: '/assumptions',     icon: ListChecks      }, // TASK-03
      { labelKey: 'nav.aiInsights',        path: '/ai-insights',     icon: Brain           },
      { labelKey: 'nav.valueZone',         path: '/value-zone',      icon: Lightbulb       },
      { labelKey: 'nav.mindMapping',       path: '/mind-mapping',    icon: Compass         },
      { labelKey: 'nav.notifications',     path: '/notifications',   icon: Bell            },
      { labelKey: 'nav.workspaceTeam',     path: '/workspaces',      icon: UsersRound      },
    ],
  },
  {
    labelKey: 'nav.group.account',
    items: [
      { labelKey: 'nav.settings',          path: '/account-settings',    icon: Settings },
      { labelKey: 'nav.connectedAccounts', path: '/connected-accounts',  icon: Plug     },
      { labelKey: 'nav.privacyConsent',    path: '/consent-settings',    icon: Shield   },
      { labelKey: 'nav.helpCenter',        path: '/help',                icon: CircleHelp },
    ],
  },
]

const [journeyGroup, toolsGroup, accountGroup] = NAV_GROUPS
const primaryNavigation = journeyGroup.items
const toolNavigation = toolsGroup.items
const supportNavigation = accountGroup.items
const focusableSelector = 'a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])'

function displayText(locale, nl, en) {
  return locale === 'nl' ? nl : en
}

function navigationIsActive(item, pathname) {
  return pathname === item.path || pathname.startsWith(`${item.path}/`)
}

export function ExperienceBrand({ compact = false }) {
  return <Link to="/dashboard" className="cp-experience-brand" aria-label="Changepreneurship">
    <span className="cp-brand-symbol"><ArrowUpRight size={23} strokeWidth={1.8} aria-hidden="true" /></span>
    <span><strong>Changepreneurship</strong>{!compact && <small>Venture-building simplified.</small>}</span>
  </Link>
}

function NavigationContents({ onNavigate, onLogout, user, locale, t, pathname, hasBlockers, moreOpen, setMoreOpen, mobile = false }) {
  const renderItem = (item) => {
    const Icon = item.icon || UserRound
    const active = navigationIsActive(item, pathname)
    return <Link key={item.path} to={item.path} className="cp-nav-item" aria-current={active ? 'page' : undefined} onClick={onNavigate}>
      <Icon size={20} strokeWidth={1.8} aria-hidden="true" />
      <span>{t(item.labelKey)}</span>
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
        {moreOpen && <div id={extraId} className="cp-extra-links">{toolNavigation.map(renderItem)}</div>}
      </div>
    </div>
    <div className="cp-navigation-footer">
      {supportNavigation.map(renderItem)}
      <details className="cp-account-menu">
        <summary><span className="cp-avatar" aria-hidden="true">{(user?.username || user?.email || 'U').slice(0, 2).toUpperCase()}</span><span>{user?.username || displayText(locale, 'Mijn account', 'My account')}</span><ChevronDown size={16} aria-hidden="true" /></summary>
        <div><Link to="/account-settings" onClick={onNavigate}>{displayText(locale, 'Mijn account', 'My account')}</Link><button type="button" onClick={onLogout}><LogOut size={16} aria-hidden="true" />{displayText(locale, 'Uitloggen', 'Sign out')}</button></div>
      </details>
    </div>
  </nav>
}

export default function SideNav() {
  const { user, logout } = useAuth()
  const { locale, t } = useI18n()
  const { pathname } = useLocation()
  const navigate = useNavigate()
  const { blockers } = useVentureState()
  const [mobileOpen, setMobileOpen] = useState(false)
  const [toolsChoice, setToolsChoice] = useState(null)
  const triggerRef = useRef(null)
  const dialogRef = useRef(null)
  const closeRef = useRef(null)
  const closeMobile = useCallback(() => setMobileOpen(false), [])
  const moreOpen = toolsChoice?.path === pathname ? toolsChoice.open : toolNavigation.some(item => navigationIsActive(item, pathname))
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
    const proceed = async () => { await logout(); navigate('/login') }
    // Draft-owning pages may defer this explicit sign-out until the founder
    // chooses to discard. Session expiry itself is never blocked.
    const request = new CustomEvent('cp:request-sign-out', { cancelable: true, detail: { proceed } })
    if (window.dispatchEvent(request)) await proceed()
  }
  const navProps = { onNavigate: closeMobile, onLogout: handleLogout, user, locale, t, pathname, hasBlockers: blockers.length > 0, moreOpen, setMoreOpen: toggleMore }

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
