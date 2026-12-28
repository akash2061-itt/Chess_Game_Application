import { useState } from 'react'
import { NavLink, Outlet } from 'react-router-dom'
import { buildNavigationLinks, ROUTES } from '../app/routes'
import { useAuth } from '../context/AuthContext'
import { useTheme } from '../context/ThemeContext'
import NotificationBell from './NotificationBell'
import SeasonalWeatherEffect from './SeasonalWeatherEffect'

function NavIcon({ path }) {
  const icons = {
    [ROUTES.HOME]: (
      <path d="M3 10.5 12 3l9 7.5V20a1 1 0 0 1-1 1h-5.5v-6.5h-5V21H4a1 1 0 0 1-1-1v-9.5Z" />
    ),
    [ROUTES.PLAY]: (
      <path d="M12 2a4 4 0 0 0-3 6.6V11H6v2h3v4.5L6.5 20v2h11v-2L15 17.5V13h3v-2h-3V8.6A4 4 0 0 0 12 2Z" />
    ),
    [ROUTES.AI]: (
      <path d="M12 2v3M6 7h12a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V9a2 2 0 0 1 2-2Zm2.5 5.5a1.25 1.25 0 1 0 0 2.5 1.25 1.25 0 0 0 0-2.5Zm7 0a1.25 1.25 0 1 0 0 2.5 1.25 1.25 0 0 0 0-2.5ZM9 16h6" />
    ),
    [ROUTES.PUZZLES]: (
      <path d="M14.5 3.5a2 2 0 1 1-5 0H5v4.5a2 2 0 1 1 0 5V19h6v-2.2a2 2 0 1 1 4 0V19h4v-6h-2.2a2 2 0 1 1 0-4H19V3.5h-4.5Z" />
    ),
    [ROUTES.OPENINGS]: (
      <path d="M2 9.5 12 4.5l10 5-10 5-10-5Zm4 2.3V16c0 1.6 2.7 3 6 3s6-1.4 6-3v-4.2m4-2.3v5.5" />
    ),
    [ROUTES.TOURNAMENTS]: (
      <path d="M7 4h10v3a5 5 0 0 1-10 0V4Zm-3 1h3v2a3 3 0 0 1-3-2Zm13 0h3a3 3 0 0 1-3 2V5ZM12 12v5m-4 3h8m-6-3h4" />
    ),
    [ROUTES.LEADERBOARD]: (
      <path d="M4 20V11h4v9H4Zm6 0V5h4v15h-4Zm6 0v-7h4v7h-4Z" />
    ),
    [ROUTES.FRIENDS]: (
      <path d="M9 11a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7Zm7-1a2.5 2.5 0 1 0 0-5 2.5 2.5 0 0 0 0 5ZM3 20a6 6 0 0 1 12 0m1 0a4.5 4.5 0 0 0-2.4-4" />
    ),
    [ROUTES.HISTORY]: (
      <path d="M3 12a9 9 0 1 0 3-6.7L3 8m0-5v5h5m4-1v5l3 2" />
    ),
    [ROUTES.LOCAL]: (
      <path d="M5 4h6v6H5V4Zm8 0h6v6h-6V4ZM5 14h6v6H5v-6Zm8 0h6v6h-6v-6Z" />
    ),
    [ROUTES.PROFILE]: (
      <path d="M12 12a4.2 4.2 0 1 0 0-8.4 4.2 4.2 0 0 0 0 8.4ZM4.5 20.5a7.5 7.5 0 0 1 15 0" />
    ),
    [ROUTES.MODERATION]: (
      <path d="M12 3 4 6.5v5.3c0 4.5 3.4 8.2 8 9.2 4.6-1 8-4.7 8-9.2V6.5L12 3Zm0 5v4m0 3.5h.01" />
    ),
  }
  return (
    <svg
      className="sidebar-icon"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.9"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      {icons[path] || icons[ROUTES.HOME]}
    </svg>
  )
}

export default function AppLayout() {
  const { user, isGuest, loading, logout } = useAuth()
  const { activeSeason } = useTheme()
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false)

  if (loading) {
    return <div className="main-content">Loading...</div>
  }

  const navigationLinks = buildNavigationLinks(user, isGuest)
  const showSidebar = Boolean(user || isGuest)
  const avatarInitial = user?.username ? user.username.charAt(0).toUpperCase() : 'G'

  const closeMobileMenu = () => setMobileMenuOpen(false)

  if (!showSidebar) {
    return (
      <div className={`app-shell season-bg-${activeSeason}`}>
        <SeasonalWeatherEffect season={activeSeason} />
        <main className="main-content">
          <Outlet />
        </main>
      </div>
    )
  }

  return (
    <div className={`app-shell season-bg-${activeSeason}`}>
      <SeasonalWeatherEffect season={activeSeason} />
      <header className="mobile-header">
        <NavLink to={ROUTES.HOME} className="brand" onClick={closeMobileMenu}>
          <img src="/knight-logo.jpg" alt="Chess Arena" className="brand-logo" />
          <span>Chess Arena</span>
        </NavLink>
        <div className="mobile-header-actions">
          {user && <NotificationBell />}
          <button
            type="button"
            className="btn btn-secondary mobile-menu-btn"
            aria-label="Toggle navigation"
            onClick={() => setMobileMenuOpen((open) => !open)}
          >
            {mobileMenuOpen ? '✕' : '☰'}
          </button>
        </div>
      </header>

      <aside className={`sidebar ${mobileMenuOpen ? 'sidebar-open' : ''}`}>
        <NavLink to={ROUTES.HOME} className="sidebar-brand" onClick={closeMobileMenu}>
          <img src="/knight-logo.jpg" alt="Chess Arena" className="brand-logo" />
          <span>Chess Arena</span>
        </NavLink>

        <nav className="sidebar-nav">
          {navigationLinks.map((navigationLink) => (
            <NavLink
              key={navigationLink.path}
              to={navigationLink.path}
              end={navigationLink.path === ROUTES.HOME}
              className={({ isActive }) =>
                `sidebar-link ${isActive ? 'sidebar-link-active' : ''}`
              }
              onClick={closeMobileMenu}
            >
              <NavIcon path={navigationLink.path} />
              <span>{navigationLink.label}</span>
            </NavLink>
          ))}
        </nav>

        <div className="sidebar-footer">
          {user ? (
            <>
              <div className="sidebar-desktop-alerts">
                <NotificationBell />
              </div>
              <NavLink
                to={ROUTES.PROFILE}
                className="sidebar-user-chip"
                onClick={closeMobileMenu}
              >
                <span className="sidebar-avatar">{avatarInitial}</span>
                <span className="sidebar-user-meta">
                  <strong>{user.username}</strong>
                  <span className="muted">{user.rating} Elo</span>
                </span>
              </NavLink>
              <button
                type="button"
                className="btn btn-secondary sidebar-logout-btn"
                onClick={() => {
                  closeMobileMenu()
                  logout()
                }}
              >
                Log Out
              </button>
            </>
          ) : (
            <div className="sidebar-auth-actions">
              <NavLink
                to={ROUTES.AUTH}
                className="btn"
                style={{ width: '100%' }}
                onClick={closeMobileMenu}
              >
                Sign Up
              </NavLink>
              <NavLink
                to={ROUTES.AUTH}
                className="btn btn-secondary"
                style={{ width: '100%' }}
                onClick={closeMobileMenu}
              >
                {isGuest ? 'Log In' : 'Guest / Login'}
              </NavLink>
            </div>
          )}
        </div>
      </aside>

      {mobileMenuOpen && (
        <div
          className="sidebar-backdrop"
          onClick={closeMobileMenu}
          aria-hidden="true"
        />
      )}

      <main className="main-content">
        <Outlet />
      </main>
    </div>
  )
}
