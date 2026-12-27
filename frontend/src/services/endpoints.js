export const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000/api'

export const WS_BASE_URL =
  import.meta.env.VITE_WS_BASE_URL || 'ws://127.0.0.1:8000/ws'

export const API_ENDPOINTS = {
  AUTH: {
    REGISTER: '/auth/register',
    LOGIN: '/auth/login',
    LOGOUT: '/auth/logout',
    CHANGE_PASSWORD: '/auth/change-password',
    PASSWORD_RESET: '/auth/password-reset',
    PASSWORD_RESET_CONFIRM: '/auth/password-reset/confirm',
  },
  USERS: {
    ME: '/users/me',
    MY_GAMES: '/users/me/games',
    MY_FAVORITE_GAMES: '/users/me/games/favorites',
    MY_STATISTICS: '/users/me/statistics',
  },
  MATCHMAKING: {
    QUEUE: '/matchmaking/queue',
  },
  RATINGS: {
    LEADERBOARD: '/leaderboard',
    PLAYER_RATING: (playerId) => `/players/${playerId}/rating`,
  },
  AI: {
    DIFFICULTIES: '/ai/difficulties',
    ANALYZE: '/ai/analyze',
    CREATE_GAME: '/ai/games',
    GUEST_MOVE: '/ai/games/guest/move',
    DETAIL: (gameId) => `/ai/games/${gameId}`,
    MOVE: (gameId) => `/ai/games/${gameId}/move`,
    RESIGN: (gameId) => `/ai/games/${gameId}/resign`,
  },
  PUZZLES: {
    LIST: '/puzzles',
    GENERATE: '/puzzles/generate',
    DAILY: '/puzzles/daily',
    ATTEMPT: (puzzleId) => `/puzzles/${puzzleId}/attempts`,
    HISTORY: '/puzzles/history',
    RUSH: '/puzzles/rush',
    RUSH_RUNS: '/puzzles/rush/runs',
    BATTLE_QUEUE: '/puzzles/battle/queue',
    BATTLE_DETAIL: (battleId) => `/puzzles/battle/${battleId}`,
    BATTLE_MOVE: (battleId) => `/puzzles/battle/${battleId}/move`,
    BATTLE_RESIGN: (battleId) => `/puzzles/battle/${battleId}/resign`,
    OPENINGS: '/learning/openings',
    OPENING_DETAIL: (openingId) => `/learning/openings/${openingId}`,
    OPENINGS_SYNC: '/learning/openings/sync',
  },
  GAMES: {
    CREATE: '/games',
    JOIN: '/games/join',
    ACTIVE: '/games/active',
    TIME_CONTROLS: '/games/time-controls',
    DETAIL: (gameId) => `/games/${gameId}`,
    RECORD: (gameId) => `/games/${gameId}/record`,
    FAVORITE: (gameId) => `/games/${gameId}/favorite`,
    REVIEW: (gameId) => `/games/${gameId}/review`,
    EXPORT_PGN: (gameId) => `/games/${gameId}/export/pgn`,
    RESIGN: (gameId) => `/games/${gameId}/resign`,
    DRAW: (gameId) => `/games/${gameId}/draw`,
    TIMEOUT: (gameId) => `/games/${gameId}/timeout`,
  },
  REPORTS: {
    CREATE: '/reports',
    MINE: '/reports/mine',
  },
  SOCIAL: {
    PLAYERS: '/players',
    PLAYER_PROFILE: (playerId) => `/players/${playerId}/profile`,
    FRIENDS: '/friends',
    FRIEND_REQUESTS: '/friends/requests',
    FRIEND_REQUEST_DETAIL: (requestId) => `/friends/requests/${requestId}`,
    REMOVE_FRIEND: (friendId) => `/friends/${friendId}`,
    BLOCK_PLAYER: (playerId) => `/friends/${playerId}/block`,
    INVITATIONS: '/invitations',
    CREATE_GAME_INVITATION: (gameId) => `/games/${gameId}/invitations`,
    INVITATION_DETAIL: (invitationId) => `/invitations/${invitationId}`,
  },
  CHAT: {
    GAME_MESSAGES: (gameId) => `/games/${gameId}/messages`,
  },
  NOTIFICATIONS: {
    LIST: '/notifications',
    READ: (notificationId) => `/notifications/${notificationId}/read`,
    READ_ALL: '/notifications/read-all',
  },
  TOURNAMENTS: {
    LIST_CREATE: '/tournaments',
    DETAIL: (tournamentId) => `/tournaments/${tournamentId}`,
    REGISTER: (tournamentId) => `/tournaments/${tournamentId}/register`,
    START: (tournamentId) => `/tournaments/${tournamentId}/start`,
    STANDINGS: (tournamentId) => `/tournaments/${tournamentId}/standings`,
    CURRENT_ROUND: (tournamentId) => `/tournaments/${tournamentId}/rounds/current`,
    PAIRING_RESULT: (tournamentId, pairingId) =>
      `/tournaments/${tournamentId}/pairings/${pairingId}/result`,
    MESSAGES: (tournamentId) => `/tournaments/${tournamentId}/messages`,
  },
  ADMIN: {
    REPORTS: '/admin/reports',
    REPORT_DETAIL: (reportId) => `/admin/reports/${reportId}`,
    USERS: '/admin/users',
    SUSPEND_USER: (userId) => `/admin/users/${userId}/suspend`,
    RESTORE_USER: (userId) => `/admin/users/${userId}/restore`,
  },
}

export const WS_ENDPOINTS = {
  GAME: (gameId, accessToken) =>
    `${WS_BASE_URL}/games/${gameId}/?token=${encodeURIComponent(accessToken)}`,
}
