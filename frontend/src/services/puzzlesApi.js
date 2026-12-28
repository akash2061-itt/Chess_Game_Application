import { apiRequest, getStoredToken } from './api'
import { API_ENDPOINTS } from './endpoints'

export const puzzlesApi = {
  fetchPuzzles: ({ difficulty = '', theme = '' } = {}) => {
    const params = new URLSearchParams()
    if (difficulty) {
      params.set('difficulty', difficulty)
    }
    if (theme) {
      params.set('theme', theme)
    }
    const query = params.toString() ? `?${params.toString()}` : ''
    return apiRequest(`${API_ENDPOINTS.PUZZLES.LIST}${query}`, {
      auth: Boolean(getStoredToken()),
    })
  },
  generatePuzzles: ({ count = 10, difficulty = '', theme = '' } = {}) =>
    apiRequest(API_ENDPOINTS.PUZZLES.GENERATE, {
      method: 'POST',
      body: { count, difficulty: difficulty || undefined, theme: theme || undefined },
      auth: Boolean(getStoredToken()),
    }),
  fetchDailyPuzzle: () =>
    apiRequest(API_ENDPOINTS.PUZZLES.DAILY, { auth: Boolean(getStoredToken()) }),
  submitAttempt: (puzzleId, moveInput, { isDaily = false } = {}) =>
    apiRequest(API_ENDPOINTS.PUZZLES.ATTEMPT(puzzleId), {
      method: 'POST',
      body: {
        ...(Array.isArray(moveInput) ? { moves: moveInput } : { uci: moveInput }),
        is_daily: isDaily,
      },
      auth: Boolean(getStoredToken()),
    }),
  fetchHistory: () => apiRequest(API_ENDPOINTS.PUZZLES.HISTORY),
  fetchRushSummary: (mode = '5MIN') =>
    apiRequest(`${API_ENDPOINTS.PUZZLES.RUSH}?mode=${encodeURIComponent(mode)}`, {
      auth: Boolean(getStoredToken()),
    }),
  recordRushRun: (payload) =>
    apiRequest(API_ENDPOINTS.PUZZLES.RUSH_RUNS, {
      method: 'POST',
      body: payload,
    }),
  joinBattleQueue: () =>
    apiRequest(API_ENDPOINTS.PUZZLES.BATTLE_QUEUE, { method: 'POST' }),
  leaveBattleQueue: () =>
    apiRequest(API_ENDPOINTS.PUZZLES.BATTLE_QUEUE, { method: 'DELETE' }),
  fetchBattle: (battleId) =>
    apiRequest(API_ENDPOINTS.PUZZLES.BATTLE_DETAIL(battleId)),
  submitBattleMove: (battleId, moveInput) =>
    apiRequest(API_ENDPOINTS.PUZZLES.BATTLE_MOVE(battleId), {
      method: 'POST',
      body: Array.isArray(moveInput) ? { moves: moveInput } : { uci: moveInput },
    }),
  resignBattle: (battleId) =>
    apiRequest(API_ENDPOINTS.PUZZLES.BATTLE_RESIGN(battleId), { method: 'POST' }),
  fetchOpeningForMoves: (moveHistoryUci = []) => {
    const query = moveHistoryUci.length > 0 ? `?moves=${moveHistoryUci.join(',')}` : ''
    return apiRequest(`${API_ENDPOINTS.PUZZLES.OPENINGS}${query}`, { auth: false })
  },
  fetchOpeningsArchive: ({
    query = '',
    side = '',
    level = '',
    family = '',
    limit = 24,
    offset = 0,
  } = {}) => {
    const params = new URLSearchParams()
    if (query) {
      params.set('query', query)
    }
    if (side && side !== 'ALL' && side !== 'BOOKMARKED') {
      params.set('side', side)
    }
    if (level && level !== 'ALL') {
      params.set('level', level)
    }
    if (family && family !== 'ALL') {
      params.set('family', family)
    }
    params.set('limit', String(limit))
    params.set('offset', String(offset))
    return apiRequest(`${API_ENDPOINTS.PUZZLES.OPENINGS}?${params.toString()}`, {
      auth: false,
    })
  },
  fetchOpeningDetail: (openingId) =>
    apiRequest(API_ENDPOINTS.PUZZLES.OPENING_DETAIL(openingId), { auth: false }),
  syncOpenings: () =>
    apiRequest(API_ENDPOINTS.PUZZLES.OPENINGS_SYNC, { method: 'POST', auth: false }),
}
