/**
 * SideNav — left sidebar navigation for authenticated users.
 * Fixed on desktop, slide-over on mobile.
 */
import React, { useCallback, useEffect, useRef, useState } from 'react'
import { Link, useLocation, useNavigate } from 'react-router'
import { useAuth } from '../../contexts/AuthContext'
import { useI18n } from '../../contexts/I18nContext.jsx'
import { useVentureState } from '../../contexts/VentureStateContext' // Sprint E5
import {
  LayoutDashboard, ClipboardList, TrendingUp, Users, Map,
  Brain, Settings, LogOut, ChevronRight, Menu, X,
  Compass, Lightbulb, Target, Plug, Shield, Zap, FlaskConical,
  Trophy, ListChecks, Building2, Blocks, Bell, CircleHelp, UsersRound, Wallet,
} from 'lucide-react'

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

const FOCUSABLE_SELECTOR = [
  'a[href]',
  'button:not([disabled])',
  'input:not([disabled])',
  'select:not([disabled])',
  'textarea:not([disabled])',
  '[tabindex]:not([tabindex="-1"])',
].join(',')

function NavItem({ item, collapsed, onClick, hasBlocker }) {
  const { t } = useI18n()
  const location = useLocation()
  const active = location.pathname === item.path ||
    (item.path !== '/dashboard' && location.pathname.startsWith(item.path))
  const Icon = item.icon

  return (
    <Link
      to={item.path}
      onClick={onClick}
      className={`group relative flex items-center gap-3 px-3 py-2 rounded-xl text-sm font-medium transition-all duration-150 ${
        active
          ? 'bg-indigo-500/15 border border-indigo-500/25 text-indigo-300'
          : 'text-slate-500 hover:text-white hover:bg-white/5 border border-transparent'
      }`}
      title={collapsed ? t(item.labelKey) : undefined}
    >
      <span className="relative flex-shrink-0">
        <Icon className={`h-4 w-4 ${active ? 'text-indigo-400' : 'text-slate-600 group-hover:text-slate-300'}`} />
        {/* Sprint E5: blocker badge */}
        {hasBlocker && (
          <span className="absolute -top-0.5 -right-0.5 w-2 h-2 rounded-full bg-red-500 border border-[#0a0a0f]" aria-label={t('nav.activeBlocker')} />
        )}
      </span>
      {!collapsed && <span className="truncate">{t(item.labelKey)}</span>}
      {!collapsed && active && <ChevronRight className="h-3 w-3 ml-auto text-indigo-500/60" />}
    </Link>
  )
}

export default function SideNav() {
  const { user, logout } = useAuth()
  const { t } = useI18n()
  const navigate = useNavigate()
  const [mobileOpen, setMobileOpen] = useState(false)
  const [collapsed, setCollapsed] = useState(false)
  const mobileTriggerRef = useRef(null)
  const mobileDialogRef = useRef(null)
  const mobileCloseRef = useRef(null)

  // Sprint E5: show blocker badge on Assessment and Action Center when blockers active
  const { blockers } = useVentureState()
  const hasActiveBlockers = blockers.length > 0
  const BLOCKER_PATHS = new Set(['/assessment', '/action-center'])

  const closeMobileNavigation = useCallback(() => setMobileOpen(false), [])

  const handleLogout = async () => {
    await logout()
    navigate('/login')
    closeMobileNavigation()
  }

  const handleMobileKeyDown = (event) => {
    if (event.key === 'Escape') {
      event.preventDefault()
      closeMobileNavigation()
      return
    }
    if (event.key !== 'Tab') return

    const dialog = mobileDialogRef.current
    const focusable = dialog
      ? [...dialog.querySelectorAll(FOCUSABLE_SELECTOR)].filter(element => element.getClientRects().length > 0)
      : []
    if (!focusable.length) {
      event.preventDefault()
      dialog?.focus()
      return
    }

    const first = focusable[0]
    const last = focusable[focusable.length - 1]
    const active = document.activeElement
    if (event.shiftKey && (active === first || !dialog.contains(active))) {
      event.preventDefault()
      last.focus()
    } else if (!event.shiftKey && (active === last || !dialog.contains(active))) {
      event.preventDefault()
      first.focus()
    }
  }

  useEffect(() => {
    if (!mobileOpen) return undefined

    const previouslyFocused = document.activeElement
    const mobileTrigger = mobileTriggerRef.current
    const main = document.querySelector('main')
    const previousMainInert = main?.inert ?? false
    const previousMainAriaHidden = main?.getAttribute('aria-hidden') ?? null
    const previousOverflow = document.body.style.overflow

    document.body.style.overflow = 'hidden'
    if (main) {
      main.inert = true
      main.setAttribute('aria-hidden', 'true')
    }
    const focusFrame = window.requestAnimationFrame(() => mobileCloseRef.current?.focus())

    return () => {
      window.cancelAnimationFrame(focusFrame)
      document.body.style.overflow = previousOverflow
      if (main) {
        main.inert = previousMainInert
        if (previousMainAriaHidden === null) main.removeAttribute('aria-hidden')
        else main.setAttribute('aria-hidden', previousMainAriaHidden)
      }
      const focusTarget = previouslyFocused?.isConnected ? previouslyFocused : mobileTrigger
      window.requestAnimationFrame(() => focusTarget?.focus?.())
    }
  }, [mobileOpen])

  useEffect(() => {
    const desktop = window.matchMedia('(min-width: 768px)')
    const closeAtDesktop = (event) => {
      if (event.matches) closeMobileNavigation()
    }
    desktop.addEventListener('change', closeAtDesktop)
    return () => desktop.removeEventListener('change', closeAtDesktop)
  }, [closeMobileNavigation])

  const Sidebar = ({ mobile = false }) => (
    <nav aria-label={t('nav.title')} className={`flex flex-col h-full bg-[#0a0a0f] border-r border-white/[0.06] ${
      mobile ? 'w-64' : collapsed ? 'w-[60px]' : 'w-56'
    } transition-all duration-200`}>

      {/* Logo / brand */}
      <div className={`flex items-center gap-2.5 px-4 h-14 border-b border-white/[0.06] shrink-0 ${collapsed ? 'justify-center' : ''}`}>
        <div className="w-7 h-7 rounded-lg bg-gradient-to-br from-indigo-500 to-purple-600 flex items-center justify-center flex-shrink-0">
          <TrendingUp className="h-4 w-4 text-white" />
        </div>
        {(!collapsed || mobile) && (
          <span className="text-sm font-bold text-white tracking-tight truncate">Changepreneurship</span>
        )}
        {!mobile && (
          <button
            onClick={() => setCollapsed(v => !v)}
            aria-label={collapsed ? t('nav.expand') : t('nav.collapse')}
            aria-expanded={!collapsed}
            className="ml-auto text-slate-700 hover:text-slate-400 transition-colors"
          >
            <Menu className="h-4 w-4" />
          </button>
        )}
      </div>

      {/* Nav groups */}
      <div className="flex-1 overflow-y-auto px-2 py-3 space-y-4">
        {NAV_GROUPS.map(group => (
          <div key={group.labelKey}>
            {(!collapsed || mobile) && (
              <p className="px-3 mb-1 text-[10px] font-bold text-slate-700 uppercase tracking-widest">
                {t(group.labelKey)}
              </p>
            )}
            <div className="space-y-0.5">
              {group.items.map(item => (
                <NavItem
                  key={item.path}
                  item={item}
                  collapsed={collapsed && !mobile}
                  onClick={() => setMobileOpen(false)}
                  hasBlocker={hasActiveBlockers && BLOCKER_PATHS.has(item.path)}
                />
              ))}
            </div>
          </div>
        ))}
      </div>

      {/* User footer */}
      <div className={`px-2 py-3 border-t border-white/[0.06] shrink-0 ${collapsed && !mobile ? 'flex justify-center' : ''}`}>
        {(!collapsed || mobile) ? (
          <div className="flex items-center gap-2 px-2 mb-2">
            <div className="w-7 h-7 rounded-full bg-gradient-to-br from-indigo-500/30 to-purple-600/30 border border-indigo-500/30 flex items-center justify-center flex-shrink-0">
              <span className="text-xs font-bold text-indigo-300">
                {(user?.username || user?.email || 'U')[0].toUpperCase()}
              </span>
            </div>
            <div className="flex-1 min-w-0">
              <p className="text-xs font-medium text-white truncate">{user?.username || user?.email || t('nav.user')}</p>
              <p className="text-[10px] text-slate-600 truncate">{user?.email || ''}</p>
            </div>
          </div>
        ) : null}
        <button
          onClick={handleLogout}
          className={`flex items-center gap-2 px-3 py-2 rounded-xl text-sm text-slate-600 hover:text-red-400 hover:bg-red-500/5 transition-colors w-full ${
            collapsed && !mobile ? 'justify-center' : ''
          }`}
          title={collapsed && !mobile ? t('nav.signOut') : undefined}
        >
          <LogOut className="h-4 w-4 flex-shrink-0" />
          {(!collapsed || mobile) && <span>{t('nav.signOut')}</span>}
        </button>
      </div>
    </nav>
  )

  return (
    <>
      {/* Desktop sidebar — sticky in flex layout */}
      <div className="hidden md:flex flex-col sticky top-0 h-screen z-40 flex-shrink-0 overflow-hidden">
        <Sidebar />
      </div>

      {/* Mobile hamburger button */}
      <button
        onClick={() => setMobileOpen(true)}
        ref={mobileTriggerRef}
        aria-label={t('nav.open')}
        aria-expanded={mobileOpen}
        aria-controls="mobile-navigation-dialog"
        className="md:hidden fixed top-3 left-3 z-50 p-2 rounded-lg bg-[#0a0a0f] border border-white/10 text-slate-400 hover:text-white"
      >
        <Menu className="h-5 w-5" />
      </button>

      {/* Mobile slide-over */}
      {mobileOpen && (
        <>
          <div
            aria-hidden="true"
            className="md:hidden fixed inset-0 z-40 bg-black/60 backdrop-blur-sm"
            onMouseDown={closeMobileNavigation}
          />
          <div
            id="mobile-navigation-dialog"
            ref={mobileDialogRef}
            role="dialog"
            aria-modal="true"
            aria-label={t('nav.title')}
            tabIndex={-1}
            onKeyDown={handleMobileKeyDown}
            className="md:hidden fixed left-0 top-0 bottom-0 z-50 flex"
          >
            <button
              ref={mobileCloseRef}
              onClick={closeMobileNavigation}
              aria-label={t('nav.close')}
              className="absolute top-3 right-3 p-1.5 rounded-lg text-slate-500 hover:text-white"
            >
              <X className="h-4 w-4" />
            </button>
            <Sidebar mobile />
          </div>
        </>
      )}
    </>
  )
}
