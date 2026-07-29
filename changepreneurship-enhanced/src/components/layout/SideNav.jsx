/**
 * SideNav — left sidebar navigation for authenticated users.
 * Fixed on desktop, slide-over on mobile.
 */
import React, { useState } from 'react'
import { Link, useLocation, useNavigate } from 'react-router'
import { useAuth } from '../../contexts/AuthContext'
import { useVentureState } from '../../contexts/VentureStateContext' // Sprint E5
import {
  LayoutDashboard, ClipboardList, TrendingUp, Users, Map,
  Brain, Settings, LogOut, ChevronRight, Menu, X,
  Compass, Lightbulb, Target, Plug, Shield, Zap, FlaskConical,
  Trophy, ListChecks, Building2, Blocks, Bell, CircleHelp, UsersRound,
} from 'lucide-react'

const NAV_GROUPS = [
  {
    label: 'Journey',
    items: [
      { label: 'Dashboard',          path: '/dashboard',        icon: LayoutDashboard },
      { label: 'Assessment',         path: '/assessment',       icon: ClipboardList   },
      { label: 'Venture Profile',    path: '/venture-profile',  icon: Target          },
      { label: 'Strategy Engine',    path: '/strategy-engine',      icon: Map             },
      { label: 'Venture Builder',    path: '/venture-builder',      icon: Blocks          },
      { label: 'Venture Environment', path: '/venture-environment',  icon: Building2       }, // TASK-07
      { label: 'Post-Journey',        path: '/post-journey',         icon: Trophy          },
    ],
  },
  {
    label: 'Tools',
    items: [
      { label: 'Action Center',      path: '/action-center',   icon: Zap             },
      { label: 'Evidence Ledger',    path: '/evidence-ledger', icon: FlaskConical    }, // Sprint E3
      { label: 'Assumption Tracker', path: '/assumptions',     icon: ListChecks      }, // TASK-03
      { label: 'AI Insights',        path: '/ai-insights',     icon: Brain           },
      { label: 'Value Zone',      path: '/value-zone',      icon: Lightbulb       },
      { label: 'Mind Mapping',    path: '/mind-mapping',    icon: Compass         },
      { label: 'Notifications',   path: '/notifications',   icon: Bell            },
      { label: 'Workspace & Team', path: '/workspaces',      icon: UsersRound      },
    ],
  },
  {
    label: 'Account',
    items: [
      { label: 'Settings',           path: '/account-settings',    icon: Settings },
      { label: 'Connected Accounts', path: '/connected-accounts',  icon: Plug     },
      { label: 'Privacy & Consent',  path: '/consent-settings',    icon: Shield   },
      { label: 'Help Center',        path: '/help',                icon: CircleHelp },
    ],
  },
]

function NavItem({ item, collapsed, onClick, hasBlocker }) {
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
      title={collapsed ? item.label : undefined}
    >
      <span className="relative flex-shrink-0">
        <Icon className={`h-4 w-4 ${active ? 'text-indigo-400' : 'text-slate-600 group-hover:text-slate-300'}`} />
        {/* Sprint E5: blocker badge */}
        {hasBlocker && (
          <span className="absolute -top-0.5 -right-0.5 w-2 h-2 rounded-full bg-red-500 border border-[#0a0a0f]" aria-label="Active blocker" />
        )}
      </span>
      {!collapsed && <span className="truncate">{item.label}</span>}
      {!collapsed && active && <ChevronRight className="h-3 w-3 ml-auto text-indigo-500/60" />}
    </Link>
  )
}

export default function SideNav() {
  const { user, logout } = useAuth()
  const navigate = useNavigate()
  const [mobileOpen, setMobileOpen] = useState(false)
  const [collapsed, setCollapsed] = useState(false)

  // Sprint E5: show blocker badge on Assessment and Action Center when blockers active
  const { blockers } = useVentureState()
  const hasActiveBlockers = blockers.length > 0
  const BLOCKER_PATHS = new Set(['/assessment', '/action-center'])

  const handleLogout = async () => {
    await logout()
    navigate('/login')
    setMobileOpen(false)
  }

  const Sidebar = ({ mobile = false }) => (
    <div className={`flex flex-col h-full bg-[#0a0a0f] border-r border-white/[0.06] ${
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
            aria-label={collapsed ? 'Expand navigation' : 'Collapse navigation'}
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
          <div key={group.label}>
            {(!collapsed || mobile) && (
              <p className="px-3 mb-1 text-[10px] font-bold text-slate-700 uppercase tracking-widest">
                {group.label}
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
              <p className="text-xs font-medium text-white truncate">{user?.username || user?.email || 'User'}</p>
              <p className="text-[10px] text-slate-600 truncate">{user?.email || ''}</p>
            </div>
          </div>
        ) : null}
        <button
          onClick={handleLogout}
          className={`flex items-center gap-2 px-3 py-2 rounded-xl text-sm text-slate-600 hover:text-red-400 hover:bg-red-500/5 transition-colors w-full ${
            collapsed && !mobile ? 'justify-center' : ''
          }`}
          title={collapsed && !mobile ? 'Sign out' : undefined}
        >
          <LogOut className="h-4 w-4 flex-shrink-0" />
          {(!collapsed || mobile) && <span>Sign out</span>}
        </button>
      </div>
    </div>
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
        aria-label="Open navigation"
        aria-expanded={mobileOpen}
        className="md:hidden fixed top-3 left-3 z-50 p-2 rounded-lg bg-[#0a0a0f] border border-white/10 text-slate-400 hover:text-white"
      >
        <Menu className="h-5 w-5" />
      </button>

      {/* Mobile slide-over */}
      {mobileOpen && (
        <>
          <div
            className="md:hidden fixed inset-0 z-40 bg-black/60 backdrop-blur-sm"
            onClick={() => setMobileOpen(false)}
          />
          <div className="md:hidden fixed left-0 top-0 bottom-0 z-50 flex">
            <Sidebar mobile />
            <button
              onClick={() => setMobileOpen(false)}
              aria-label="Close navigation"
              className="absolute top-3 right-3 p-1.5 rounded-lg text-slate-500 hover:text-white"
            >
              <X className="h-4 w-4" />
            </button>
          </div>
        </>
      )}
    </>
  )
}
