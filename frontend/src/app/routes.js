export const ROUTES = {
  HOME: '/',
  AUTH: '/auth',
  PLAY: '/play',
  GAME: '/games/:gameId',
  GAME_REPLAY: '/games/:gameId/replay',
  LOCAL: '/local',
  HISTORY: '/history',
  LEADERBOARD: '/leaderboard',
  PROFILE: '/profile',
  MODERATION: '/moderation',
}

export const ADMIN_ROLE = 'ADMIN'

export function gameRoomPath(gameId) {
  return `/games/${gameId}`
}

export function gameReplayPath(gameId) {
  return `/games/${gameId}/replay`
}

export function buildNavigationLinks(user, isGuest) {
  if (!user && !isGuest) {
    return []
  }

  const links = [{ path: ROUTES.HOME, label: 'Dashboard' }]

  if (user) {
    links.push({ path: ROUTES.PLAY, label: 'Play' })
    links.push({ path: ROUTES.HISTORY, label: 'History' })
  }

  links.push({ path: ROUTES.LEADERBOARD, label: 'Leaderboard' })
  links.push({ path: ROUTES.LOCAL, label: 'Local 2P' })

  if (user) {
    links.push({ path: ROUTES.PROFILE, label: 'Profile' })
    links.push({
      path: ROUTES.MODERATION,
      label: user.role === ADMIN_ROLE ? 'Moderation' : 'Reports',
    })
  }

  return links
}
