export const ROUTES = {
  HOME: '/',
  AUTH: '/auth',
  PROFILE: '/profile',
  MODERATION: '/moderation',
}

export const ADMIN_ROLE = 'ADMIN'

export function buildNavigationLinks(user, isGuest) {
  if (!user && !isGuest) {
    return []
  }

  const links = [{ path: ROUTES.HOME, label: 'Dashboard' }]

  if (user) {
    links.push({ path: ROUTES.PROFILE, label: 'Profile' })
    links.push({
      path: ROUTES.MODERATION,
      label: user.role === ADMIN_ROLE ? 'Moderation' : 'Reports',
    })
  }

  return links
}
