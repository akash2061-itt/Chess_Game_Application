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
  fetchOpeningForMoves: (moveHistoryUci = []) => {
    const query = moveHistoryUci.length > 0 ? `?moves=${moveHistoryUci.join(',')}` : ''
    return apiRequest(`${API_ENDPOINTS.PUZZLES.OPENINGS}${query}`, { auth: false })
  },
}
